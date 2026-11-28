"""DataUpdateCoordinator for Paradigma SystaSmartC (Read-Only)."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DEV_CONTROLLER,
    DEV_FRISCHWASSER,
    DEV_HK1,
    DEV_HK2,
    DEV_HK_OTHER,
    DEV_PUFFER,
    DEV_SMARTHOME,
    DEV_WAERMEPUMPE,
    DEV_WARMWASSER,
    DOMAIN,
)
from .etp_client import (
    ControllerParam,
    ParadigmaAuthError,
    ParadigmaConnectionError,
    ParadigmaReadOnlyClient,
)

_LOGGER = logging.getLogger(__name__)


def build_device_infos(
    controller_id: str,
    controller_title: str,
    data: dict[int, ControllerParam],
) -> dict[str, DeviceInfo]:
    """Create one DeviceInfo per logical heating category, linked via_device to the controller."""
    hk1_label = str(data[6153].value).strip() if 6153 in data and data[6153].value else ""
    hk2_label = str(data[6206].value).strip() if 6206 in data and data[6206].value else ""

    hk1_name = f"Heizkreis 1 ({hk1_label})" if hk1_label else "Heizkreis 1"
    hk2_name = f"Heizkreis 2 ({hk2_label})" if hk2_label else "Heizkreis 2"

    parent_ident = (DOMAIN, controller_id)

    def _sub_device(key: str, name: str, model: str) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, f"{controller_id}_{key}")},
            name=name,
            manufacturer="Paradigma (Ritter Energie)",
            model=model,
            via_device=parent_ident,
        )

    return {
        DEV_CONTROLLER: DeviceInfo(
            identifiers={parent_ident},
            name=f"{controller_title} – Allgemein",
            manufacturer="Paradigma (Ritter Energie)",
            model="SystaSmartC",
        ),
        DEV_HK1: _sub_device(DEV_HK1, hk1_name, "SystaSmartC Heizkreis 1"),
        DEV_HK2: _sub_device(DEV_HK2, hk2_name, "SystaSmartC Heizkreis 2"),
        DEV_HK_OTHER: _sub_device(DEV_HK_OTHER, "Heizkreise (Allgemein)", "SystaSmartC Heizkreise"),
        DEV_WARMWASSER: _sub_device(DEV_WARMWASSER, "Warmwasser & Zirkulation", "SystaSmartC Warmwasser"),
        DEV_PUFFER: _sub_device(DEV_PUFFER, "Pufferspeicher", "SystaSmartC Pufferspeicher"),
        DEV_WAERMEPUMPE: _sub_device(DEV_WAERMEPUMPE, "Wärmepumpe / Wärmeerzeuger", "Paradigma Wärmeerzeuger"),
        DEV_FRISCHWASSER: _sub_device(DEV_FRISCHWASSER, "Frischwasserstation / Speicher", "SystaSmartC Frischwasser"),
        DEV_SMARTHOME: _sub_device(DEV_SMARTHOME, "Smarthome / SmartGrid / Netzwerk", "SystaSmartC Smarthome"),
    }


class ParadigmaCoordinator(DataUpdateCoordinator[dict[int, ControllerParam]]):
    """Coordinator that periodically reads values and executes writes on the SystaSmartC."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: ParadigmaReadOnlyClient,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{client.host}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client

    async def _async_update_data(self) -> dict[int, ControllerParam]:
        try:
            return await self.hass.async_add_executor_job(self.client.fetch_all)
        except ParadigmaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ParadigmaConnectionError as err:
            raise UpdateFailed(str(err)) from err

    async def async_write_param(self, param_id: int, value: int | float) -> None:
        """Write a new value to a controller parameter and refresh data."""
        param = self.data.get(param_id) if self.data else None
        if param is None:
            raise HomeAssistantError(
                f"Parameter {param_id} ist auf dem Regler derzeit nicht verfügbar."
            )
        try:
            await self.hass.async_add_executor_job(
                self.client.write_param, param, value
            )
        except ParadigmaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ParadigmaConnectionError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_request_refresh()
