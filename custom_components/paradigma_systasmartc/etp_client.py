"""ETP TCP client for Paradigma SystaSmartC controllers."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import socket
import threading
from typing import Any, Iterator

from cryptography.hazmat.primitives import padding as sym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import (
    CMD_HANDSHAKE,
    CMD_LOGIN_DEFAULT,
    CMD_READ_ALL_VALUES,
    CMD_READ_DATETIME,
    CMD_READ_ID_TABLE,
    CMD_READ_VERSION,
    CMD_WRITE_VALUE_PREFIX,
    DEFAULT_PORT,
    ETP_IV,
    FACTORS,
    TYPE_SIZES,
)


MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class ParadigmaConnectionError(Exception):
    """Raised when connecting to or communicating with the controller fails."""


class ParadigmaAuthError(ParadigmaConnectionError):
    """Raised when decryption fails due to an invalid controller password."""


@dataclass
class ControllerParam:
    """Single decoded parameter from the SystaSmartC controller."""

    param_id: int
    index: int
    index_high: int
    index_low: int
    vtype: int
    unit: int
    factor: int
    status: int = 0
    value: Any = None
    step_size: float | None = None
    lower_limit: float | None = None
    upper_limit: float | None = None

    @property
    def has_dynamic_limits(self) -> bool:
        """Return True if controller reported dynamic limits (status bit 0x20)."""
        return bool(self.status & 0x20)


class ParadigmaReadOnlyClient:
    """Local TCP ETP client for Paradigma SystaSmartC.

    Opens a short-lived socket per request and closes it immediately afterwards so
    that the controller's maximum of 3 concurrent connections is not blocked.
    """

    def __init__(
        self,
        host: str,
        password: str,
        port: int = DEFAULT_PORT,
        timeout: float = 8.0,
    ) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self._key = self._derive_key(password)
        self._lock = threading.Lock()

    @staticmethod
    def _derive_key(password: str) -> bytes:
        d = hashlib.md5(password.encode("utf-8")).digest()
        return (
            d[4:8]
            + d[12:16]
            + d[4:8]
            + d[8:12]
            + d[0:4]
            + d[12:16]
            + d[8:12]
            + d[0:4]
        )

    def _aes_encrypt(self, data: bytes) -> bytes:
        padder = sym_padding.PKCS7(128).padder()
        padded = padder.update(data) + padder.finalize()
        encryptor = Cipher(algorithms.AES(self._key), modes.CBC(ETP_IV)).encryptor()
        return encryptor.update(padded) + encryptor.finalize()

    def _aes_decrypt(self, data: bytes) -> bytes:
        try:
            decryptor = Cipher(algorithms.AES(self._key), modes.CBC(ETP_IV)).decryptor()
            padded = decryptor.update(data) + decryptor.finalize()
            unpadder = sym_padding.PKCS7(128).unpadder()
            return unpadder.update(padded) + unpadder.finalize()
        except ValueError as err:
            raise ParadigmaAuthError(
                "Entschlüsselung fehlgeschlagen – bitte Regler-Passwort prüfen."
            ) from err

    def _encrypt_frame(self, payload: bytes, seq: int) -> bytes:
        ct = self._aes_encrypt(b"\x00\xff" + payload)
        block_count = len(ct) // 16
        return bytes([0x00, seq & 0xFF, block_count]) + ct

    @staticmethod
    def _is_incomplete(buf: bytes) -> bool:
        pos = 0
        while True:
            if len(buf) < pos + 3:
                return True
            more = buf[pos]
            frame_len = buf[pos + 2] * 16 + 3
            if len(buf) < pos + frame_len:
                return True
            if more == 0:
                return False
            if more == 1:
                pos += frame_len
            else:
                return False

    def _decrypt_frames(self, raw: bytes) -> bytes:
        out = bytearray()
        pos = 0
        while pos < len(raw):
            if len(raw) < pos + 3:
                raise ParadigmaConnectionError("Unvollständiger ETP-Frame empfangen.")
            more = raw[pos]
            blocks = raw[pos + 2]
            end = pos + 3 + blocks * 16
            if blocks == 0 or end > len(raw):
                raise ParadigmaConnectionError("Unvollständiger ETP-Frame empfangen.")
            pt = self._aes_decrypt(raw[pos + 3 : end])
            if len(pt) > 2:
                out.extend(pt[2:])
            pos = end
            if more == 0:
                break
        return bytes(out)

    def _send_recv(self, sock: socket.socket, payload: bytes, seq: int) -> bytes:
        sock.sendall(self._encrypt_frame(payload, seq))
        buf = bytearray()
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) > MAX_RESPONSE_BYTES:
                raise ParadigmaConnectionError(
                    "Antwort vom Regler überschreitet die maximale Größe."
                )
            if not self._is_incomplete(bytes(buf)):
                break
        if not buf:
            raise ParadigmaConnectionError("Keine Antwort vom Regler erhalten.")
        resp = self._decrypt_frames(bytes(buf))
        if len(resp) >= 3 and resp[1] == 8:
            resp = resp[3:]
        return resp

    @staticmethod
    def _iter_records(data: bytes) -> Iterator[bytes]:
        pos = 0
        n = len(data)
        while pos < n:
            length = 0
            len_bytes = 0
            while True:
                if pos + len_bytes >= n:
                    return
                b = data[pos + len_bytes]
                length = (length << 7) + (b & 0x7F)
                len_bytes += 1
                if b <= 0x7F:
                    break
            start = pos + len_bytes - 1
            end = pos + len_bytes + length
            pos = end
            if end <= n:
                yield data[start:end]

    @staticmethod
    def _decode_signed(val: int, vtype: int) -> int:
        if vtype == 1 and (val & 0x80):
            return val - 0x100
        if vtype == 3 and (val & 0x8000):
            return val - 0x10000
        if vtype == 5 and (val & 0x80000000):
            return val - 0x100000000
        return val

    def _scale_value(self, signed_val: int, factor_id: int) -> int | float:
        factor = FACTORS.get(factor_id, 1.0)
        if factor == 1.0:
            return signed_val
        return round(signed_val * factor, 6)

    @staticmethod
    def _encode_write_command(param: ControllerParam, value: int | float) -> bytes:
        """Encode an ETP opcode 0x11 write record."""
        if param.vtype not in TYPE_SIZES:
            raise ParadigmaConnectionError(
                f"Parameter {param.param_id} (Typ {param.vtype}) unterstützt kein numerisches Schreiben."
            )
        factor = FACTORS.get(param.factor, 1.0)
        raw_val = int(round(value / factor)) if factor != 1.0 else int(round(value))
        try:
            val_bytes = raw_val.to_bytes(4, "big", signed=True)
        except OverflowError as err:
            raise ParadigmaConnectionError(
                f"Wert {value} außerhalb des gültigen 32-Bit-Bereichs für Parameter {param.param_id}."
            ) from err
        return (
            CMD_WRITE_VALUE_PREFIX
            + bytes([param.index_high & 0xFF, param.index_low & 0xFF])
            + val_bytes
        )

    def _run_session(self, payload: bytes) -> bytes:
        """Execute handshake + single encrypted command payload on a short-lived socket."""
        with self._lock:
            try:
                sock = socket.create_connection(
                    (self.host, self.port), timeout=self.timeout
                )
            except OSError as err:
                raise ParadigmaConnectionError(
                    f"Verbindung zu {self.host}:{self.port} fehlgeschlagen: {err}"
                ) from err

            try:
                sock.settimeout(self.timeout)
                seq = 3
                # 1. Encrypted handshake [2, 6, 2]
                self._send_recv(sock, CMD_HANDSHAKE, seq)

                # 2. Send payload
                seq = (seq + 2) & 0xFF
                return self._send_recv(sock, payload, seq)
            except ParadigmaConnectionError:
                raise
            except OSError as err:
                raise ParadigmaConnectionError(
                    f"Kommunikationsfehler mit {self.host}:{self.port}: {err}"
                ) from err
            finally:
                try:
                    sock.close()
                except OSError:
                    pass

    def write_param(self, param: ControllerParam, value: int | float) -> None:
        """Write a numeric/enum/boolean value to a single controller parameter."""
        if param.lower_limit is not None and value < param.lower_limit:
            raise ParadigmaConnectionError(
                f"Wert {value} liegt unter dem Minimum ({param.lower_limit}) für Parameter {param.param_id}."
            )
        if param.upper_limit is not None and value > param.upper_limit:
            raise ParadigmaConnectionError(
                f"Wert {value} liegt über dem Maximum ({param.upper_limit}) für Parameter {param.param_id}."
            )

        write_cmd = (
            CMD_LOGIN_DEFAULT
            + self._encode_write_command(param, value)
            + CMD_HANDSHAKE
        )
        resp = self._run_session(write_cmd)

        for rec in self._iter_records(resp):
            if len(rec) >= 3 and rec[1] == 0x11 and rec[2] != 0:
                raise ParadigmaConnectionError(
                    f"Regler hat Schreibvorgang für Parameter {param.param_id} abgelehnt (Fehlercode {rec[2]})."
                )

    def fetch_all(self) -> dict[int, ControllerParam]:
        """Connect, read ID table + all active parameter values, and close socket.

        Returns a dict keyed by param_id for all active parameters with a valid value.
        """
        read_cmd = (
            CMD_LOGIN_DEFAULT
            + CMD_READ_DATETIME
            + CMD_READ_ID_TABLE
            + CMD_READ_ALL_VALUES
            + CMD_READ_VERSION
            + CMD_HANDSHAKE
        )
        resp = self._run_session(read_cmd)

        by_index: dict[int, ControllerParam] = {}
        for rec in self._iter_records(resp):
            if len(rec) < 2:
                continue
            opcode = rec[1]
            if opcode == 0x0F and len(rec) >= 25:
                idx = (rec[2] << 8) | rec[3]
                vtype = 58 if rec[6] == 58 else (rec[6] & 0x0F)
                param_id = (rec[19] << 8) | rec[20]
                factor_id = rec[23]
                step_size: float | None = None
                lower_limit: float | None = None
                upper_limit: float | None = None
                if vtype in TYPE_SIZES:
                    raw_step = self._decode_signed(int.from_bytes(rec[7:9], "big"), vtype)
                    raw_min = self._decode_signed(int.from_bytes(rec[9:13], "big"), vtype)
                    raw_max = self._decode_signed(int.from_bytes(rec[13:17], "big"), vtype)
                    if raw_step > 0:
                        step_size = float(self._scale_value(raw_step, factor_id))
                    if raw_min < raw_max:
                        lower_limit = float(self._scale_value(raw_min, factor_id))
                        upper_limit = float(self._scale_value(raw_max, factor_id))
                by_index[idx] = ControllerParam(
                    param_id=param_id,
                    index=idx,
                    index_high=rec[2],
                    index_low=rec[3],
                    vtype=vtype,
                    unit=rec[24],
                    factor=factor_id,
                    step_size=step_size,
                    lower_limit=lower_limit,
                    upper_limit=upper_limit,
                )
            elif opcode == 0x17 and len(rec) >= 5:
                idx = (rec[2] << 8) | rec[3]
                param = by_index.get(idx)
                if not param:
                    continue
                param.status = rec[4]
                if not (param.status & 0x10):
                    continue
                payload = rec[5:]
                if param.vtype in TYPE_SIZES:
                    size = TYPE_SIZES[param.vtype]
                    if (param.status & 0x20) and len(payload) >= size * 4:
                        raw_step = self._decode_signed(
                            int.from_bytes(payload[0:size], "big"), param.vtype
                        )
                        raw_min = self._decode_signed(
                            int.from_bytes(payload[size : size * 2], "big"), param.vtype
                        )
                        raw_max = self._decode_signed(
                            int.from_bytes(payload[size * 2 : size * 3], "big"), param.vtype
                        )
                        raw_val = int.from_bytes(payload[size * 3 : size * 4], "big")
                        if raw_step > 0:
                            param.step_size = float(self._scale_value(raw_step, param.factor))
                        if raw_min < raw_max:
                            param.lower_limit = float(self._scale_value(raw_min, param.factor))
                            param.upper_limit = float(self._scale_value(raw_max, param.factor))
                        signed_val = self._decode_signed(raw_val, param.vtype)
                        param.value = self._scale_value(signed_val, param.factor)
                    elif len(payload) >= size:
                        raw_val = int.from_bytes(payload[0:size], "big")
                        signed_val = self._decode_signed(raw_val, param.vtype)
                        param.value = self._scale_value(signed_val, param.factor)
                elif param.vtype == 10:
                    # factor == 3 marks binary long-term log blobs, not text
                    if param.factor == 3:
                        continue
                    # MAC address (ParamId 139): 6 raw bytes starting at rec[5]
                    if param.param_id == 139 and len(payload) == 6:
                        param.value = ":".join(f"{b:02X}" for b in payload)
                        continue
                    if len(rec) <= 7:
                        continue
                    raw_str = rec[7:].rstrip(b"\x00")
                    if not raw_str:
                        continue
                    try:
                        decoded = raw_str.decode("utf-8").strip()
                    except UnicodeDecodeError:
                        decoded = raw_str.decode("latin-1", errors="ignore").strip()
                    # Skip non-printable binary blobs (e.g. ParamId 146)
                    if decoded and all(ch.isprintable() for ch in decoded):
                        param.value = decoded

        return {
            p.param_id: p
            for p in by_index.values()
            if p.value is not None
        }
