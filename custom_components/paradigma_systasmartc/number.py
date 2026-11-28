"""Number platform for end-user settings on Paradigma SystaSmartC."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfPower, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, TYPE_SIZES, get_device_category
from .coordinator import ParadigmaCoordinator, build_device_infos
from .etp_client import ControllerParam


@dataclass(frozen=True)
class NumberSpec:
    """Definition of an end-user writable numeric parameter."""

    param_id: int
    name: str
    default_min: float
    default_max: float
    default_step: float
    unit: str | None = None
    device_class: NumberDeviceClass | None = None
    icon: str | None = None
    mode: NumberMode = NumberMode.AUTO


# Curated end-user numeric settings (no installer/system parameters)
ENDUSER_NUMBERS: tuple[NumberSpec, ...] = (
    NumberSpec(
        58,
        "Raumeinfluss",
        0.0,
        10.0,
        1.0,
        icon="mdi:home-thermometer",
    ),
    NumberSpec(
        2049,
        "Solltemperatur",
        10.0,
        65.0,
        0.5,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        2054,
        "Warmwassertemperatur Normal (Zone 1)",
        10.0,
        65.0,
        0.5,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        2055,
        "Warmwassertemperatur Komfort (Zone 1)",
        10.0,
        65.0,
        0.5,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        2060,
        "Warmwassertemperatur Normal (Zone 2)",
        10.0,
        65.0,
        0.5,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        2061,
        "Warmwassertemperatur Komfort (Zone 2)",
        10.0,
        65.0,
        0.5,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        6144,
        "Max. Vorlauftemperatur",
        20.0,
        75.0,
        1.0,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        6203,
        "Max. Vorlauftemperatur",
        20.0,
        75.0,
        1.0,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        10712,
        "E-Heizstab für Spitzenlast unter TA",
        -30.0,
        20.0,
        1.0,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        20510,
        "Max. Speichersolltemperatur",
        30.0,
        80.0,
        1.0,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        20535,
        "Solltemperatur Frischwasserstation",
        30.0,
        65.0,
        0.5,
        UnitOfTemperature.CELSIUS,
        NumberDeviceClass.TEMPERATURE,
    ),
    NumberSpec(
        24622,
        "PV-Überschuss",
        0.0,
        30000.0,
        100.0,
        UnitOfPower.WATT,
        NumberDeviceClass.POWER,
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up end-user number entities for active controller parameters."""
    coordinator: ParadigmaCoordinator = hass.data[DOMAIN][entry.entry_id]
    controller_id = entry.unique_id or entry.entry_id
    devices = build_device_infos(controller_id, entry.title, coordinator.data)

    entities: list[ParadigmaNumber] = []
    for spec in ENDUSER_NUMBERS:
        param = coordinator.data.get(spec.param_id)
        if param is None or param.vtype not in TYPE_SIZES:
            continue
        category = get_device_category(spec.param_id)
        entities.append(
            ParadigmaNumber(
                coordinator=coordinator,
                controller_id=controller_id,
                device_info=devices[category],
                spec=spec,
            )
        )

    async_add_entities(entities)


class ParadigmaNumber(CoordinatorEntity[ParadigmaCoordinator], NumberEntity):
    """Writable end-user numeric entity for Paradigma SystaSmartC."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ParadigmaCoordinator,
        controller_id: str,
        device_info: DeviceInfo,
        spec: NumberSpec,
    ) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._param_id = spec.param_id
        self._attr_unique_id = f"{controller_id}_number_{spec.param_id}"
        self._attr_name = spec.name
        self._attr_device_info = device_info
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_device_class = spec.device_class
        self._attr_mode = spec.mode
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def _param(self) -> ControllerParam | None:
        return self.coordinator.data.get(self._param_id)

    @property
    def available(self) -> bool:
        return super().available and self._param is not None

    @property
    def native_min_value(self) -> float:
        param = self._param
        if param is not None and param.lower_limit is not None:
            return param.lower_limit
        return self._spec.default_min

    @property
    def native_max_value(self) -> float:
        param = self._param
        if param is not None and param.upper_limit is not None:
            return param.upper_limit
        return self._spec.default_max

    @property
    def native_step(self) -> float:
        param = self._param
        if param is not None and param.step_size is not None and param.step_size > 0:
            return param.step_size
        return self._spec.default_step

    @property
    def native_value(self) -> float | None:
        param = self._param
        if param is None or not isinstance(param.value, (int, float)):
            return None
        return float(param.value)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_param(self._param_id, value)
