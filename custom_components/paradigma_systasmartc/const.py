"""Constants, device categories, and sensor metadata for Paradigma SystaSmartC (Read-Only)."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)

UNIT_LITERS_PER_MINUTE = "L/min"
DC_VOLUME_FLOW_RATE = getattr(SensorDeviceClass, "VOLUME_FLOW_RATE", None)
DC_TEMPERATURE_DELTA = getattr(SensorDeviceClass, "TEMPERATURE_DELTA", None)

DOMAIN = "paradigma_systasmartc"

CONF_SCAN_INTERVAL = "scan_interval"
CONF_INCLUDE_ALL_PARAMS = "include_all_params"

DEFAULT_PORT = 7260
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 3600

# ETP protocol constants
ETP_IV = bytes.fromhex("6ab193b2de71ef4008de5512c06ac834")
CMD_LOGIN_DEFAULT = bytes([9, 8]) + b"12342101"
CMD_HANDSHAKE = bytes([2, 6, 2])
CMD_READ_DATETIME = bytes([3, 9, 0, 5])
CMD_READ_ID_TABLE = bytes([4, 15, 255, 255, 255])
CMD_READ_ALL_VALUES = bytes([11, 23, 255, 255, 255, 255, 255, 255, 0, 0, 255, 255])
CMD_READ_VERSION = bytes([1, 2, 1, 5])
CMD_WRITE_VALUE_PREFIX = bytes([7, 17])  # opcode 0x11

FACTORS: dict[int, float] = {
    1: 0.1,
    2: 10.0,
    3: 0.01,
    4: 100.0,
    5: 0.001,
    6: 1000.0,
    7: 1e-4,
    8: 1e4,
    9: 1e-5,
    10: 1e5,
    11: 1e-6,
    12: 1e6,
    13: 5.0,
    14: 0.004,
    15: 1.0 / 36.0,
    16: 0.125,
    17: 1.0 / 60.0,
    18: 1.0 / 3600.0,
}

TYPE_SIZES: dict[int, int] = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4}

# Controller metricUnit -> (unit_of_measurement, device_class, default_state_class)
UNIT_MAP: dict[int, tuple[str | None, SensorDeviceClass | None, SensorStateClass | None]] = {
    1: (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    2: (UnitOfTemperature.KELVIN, DC_TEMPERATURE_DELTA, SensorStateClass.MEASUREMENT),
    6: (UNIT_LITERS_PER_MINUTE, DC_VOLUME_FLOW_RATE, SensorStateClass.MEASUREMENT),
    7: (UnitOfTime.SECONDS, SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT),
    8: (UnitOfTime.MINUTES, SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT),
    9: (UnitOfTime.HOURS, SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT),
    10: (UnitOfTime.DAYS, SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT),
    11: (PERCENTAGE, None, SensorStateClass.MEASUREMENT),
    14: (UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    37: (UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    47: (UnitOfPressure.BAR, SensorDeviceClass.PRESSURE, SensorStateClass.MEASUREMENT),
}

# Device categories (each category becomes a separate Home Assistant device)
DEV_CONTROLLER = "controller"
DEV_HK1 = "hk1"
DEV_HK2 = "hk2"
DEV_HK_OTHER = "hk_other"
DEV_WARMWASSER = "warmwasser"
DEV_PUFFER = "pufferspeicher"
DEV_WAERMEPUMPE = "waermepumpe"
DEV_FRISCHWASSER = "frischwasser"
DEV_SMARTHOME = "smarthome"

HK1_EXTRA_IDS: set[int] = {
    6302, 6307, 6319, 6331, 6332, 6341, 6347, 6355, 6357, 6379, 6380, 6393, 6418,
}
HK2_EXTRA_IDS: set[int] = {
    6303, 6315, 6333, 6334, 6342, 6348, 6356, 6358, 6369,
    6372, 6373, 6375, 6377, 6382, 6383, 6394, 6419,
}


def get_device_category(param_id: int) -> str:
    """Map a Paradigma ParamID to its Home Assistant device category."""
    block = (param_id >> 11) << 11

    if block == 0x0800:
        return DEV_WARMWASSER
    if block == 0x2000:
        return DEV_PUFFER
    if block == 0x2800:
        return DEV_WAERMEPUMPE
    if block == 0x5000:
        return DEV_FRISCHWASSER
    if block == 0x6000:
        return DEV_SMARTHOME
    if block == 0x1800:
        if param_id in (6154, 6384):  # Außentemperatur / Abgleich
            return DEV_CONTROLLER
        if (6144 <= param_id <= 6202) or (param_id in HK1_EXTRA_IDS):
            return DEV_HK1
        if (6203 <= param_id <= 6260) or (param_id in HK2_EXTRA_IDS):
            return DEV_HK2
        return DEV_HK_OTHER

    # 0x0000, 0x1000, 0x5800, 0x6800 -> Hauptgerät (Regler / Allgemein)
    return DEV_CONTROLLER


@dataclass(frozen=True)
class ParamMeta:
    """Metadata for known Paradigma SystaSmartC parameters."""

    name: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None
    value_map: dict[int, str] | None = None


HK_STATUS_MAP: dict[int, str] = {
    0: "Aus / Kein Wärmebedarf",
    1: "Heizbetrieb",
    2: "Absenkbetrieb",
    3: "Frostschutz",
    4: "Gesperrt",
    5: "Kühlbetrieb",
}

# Curated German metadata for key parameters (names are scoped to their HA device)
# Enum maps for params present in param_catalog.CATALOG_ENUMS are resolved there.
KNOWN_PARAMS: dict[int, ParamMeta] = {
    # Hauptgerät: Regler / Allgemein
    1: ParamMeta("Betriebsart", icon="mdi:thermostat"),
    6154: ParamMeta("Außentemperatur", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6384: ParamMeta("Abgleich Außentemperatur", UnitOfTemperature.KELVIN, DC_TEMPERATURE_DELTA, SensorStateClass.MEASUREMENT),

    # Gerät: Smarthome / Netzwerk
    24618: ParamMeta("IP-Adresse", icon="mdi:ip-network"),
    24620: ParamMeta("Bezeichnung", icon="mdi:chip"),
    24621: ParamMeta("SmartGrid Status", icon="mdi:transmission-tower"),
    24622: ParamMeta("PV-Überschuss", UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),

    # Gerät: Heizkreis 1
    6153: ParamMeta("Name", icon="mdi:heating-coil"),
    6155: ParamMeta("Vorlauf Ist", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6156: ParamMeta("Rücklauf Ist", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6158: ParamMeta("Volumenstrom", UNIT_LITERS_PER_MINUTE, DC_VOLUME_FLOW_RATE, SensorStateClass.MEASUREMENT),
    6160: ParamMeta("Vorlauf Soll", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6161: ParamMeta("Status", icon="mdi:radiator", value_map=HK_STATUS_MAP),
    6163: ParamMeta("Mischer Position", PERCENTAGE, None, SensorStateClass.MEASUREMENT, "mdi:valve"),
    6181: ParamMeta("Thermische Leistung", UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    6182: ParamMeta("Wärmemenge gesamt", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    6183: ParamMeta("Wärmemenge heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    6302: ParamMeta("Pumpe", PERCENTAGE, None, SensorStateClass.MEASUREMENT, "mdi:pump"),
    6144: ParamMeta("Max. Vorlauftemperatur", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),

    # Gerät: Heizkreis 2
    6206: ParamMeta("Name", icon="mdi:heating-coil"),
    6207: ParamMeta("Vorlauf Ist", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6208: ParamMeta("Rücklauf Ist", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6210: ParamMeta("Volumenstrom", UNIT_LITERS_PER_MINUTE, DC_VOLUME_FLOW_RATE, SensorStateClass.MEASUREMENT),
    6212: ParamMeta("Vorlauf Soll", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    6213: ParamMeta("Status", icon="mdi:radiator", value_map=HK_STATUS_MAP),
    6215: ParamMeta("Mischer Position", PERCENTAGE, None, SensorStateClass.MEASUREMENT, "mdi:valve"),
    6232: ParamMeta("Thermische Leistung", UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    6233: ParamMeta("Wärmemenge gesamt", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    6234: ParamMeta("Wärmemenge heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    6303: ParamMeta("Pumpe", PERCENTAGE, None, SensorStateClass.MEASUREMENT, "mdi:pump"),
    6203: ParamMeta("Max. Vorlauftemperatur", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),

    # Gerät: Pufferspeicher
    8192: ParamMeta("Temperatur oben (TPO)", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    8193: ParamMeta("Temperatur unten (TPU)", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    8195: ParamMeta("Sollwert", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),

    # Gerät: Warmwasser & Zirkulation
    2048: ParamMeta("Temperatur Ist", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    2049: ParamMeta("Solltemperatur", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    2050: ParamMeta("Speichersollwert", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    2051: ParamMeta("Status", icon="mdi:water-boiler"),
    2076: ParamMeta("Wärmemenge gesamt", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    2077: ParamMeta("Wärmemenge heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    2078: ParamMeta("Zirkulation Wärmemenge gesamt", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    2079: ParamMeta("Zirkulation Wärmemenge heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),

    # Gerät: Frischwasserstation / Speicher
    20480: ParamMeta("Speicher (TSP)", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    20481: ParamMeta("Zapftemperatur", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    20482: ParamMeta("Zirkulation Rücklauf", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    20502: ParamMeta("Speicherpumpe (PSP)", PERCENTAGE, None, SensorStateClass.MEASUREMENT, "mdi:pump"),
    20546: ParamMeta("Volumenstrom Speicher", UNIT_LITERS_PER_MINUTE, DC_VOLUME_FLOW_RATE, SensorStateClass.MEASUREMENT),

    # Gerät: Wärmepumpe / Wärmeerzeuger
    10730: ParamMeta("Vorlauf", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    10731: ParamMeta("Rücklauf", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    10732: ParamMeta("Volumenstrom", UNIT_LITERS_PER_MINUTE, DC_VOLUME_FLOW_RATE, SensorStateClass.MEASUREMENT),
    10735: ParamMeta("Elektrische Leistung", UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    10736: ParamMeta("Stromverbrauch gesamt", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    10737: ParamMeta("Stromverbrauch heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    10738: ParamMeta("COP", None, None, SensorStateClass.MEASUREMENT, "mdi:gauge"),
    10740: ParamMeta("Wärmemenge heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    10741: ParamMeta("Thermische Leistung", UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    10747: ParamMeta("Wärme aus PV-Überschuss gesamt", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    10748: ParamMeta("Wärme aus PV-Überschuss heute", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    10770: ParamMeta("Sollwert", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT),
    10786: ParamMeta("Störcode", icon="mdi:alert-circle-outline"),
    10793: ParamMeta("Max. thermische Leistung", UnitOfPower.WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
}
