"""Read-only Sensor platform for Paradigma SystaSmartC (grouped by category devices)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_INCLUDE_ALL_PARAMS,
    DOMAIN,
    KNOWN_PARAMS,
    UNIT_MAP,
    get_device_category,
)
from .coordinator import ParadigmaCoordinator, build_device_infos
from .etp_client import ControllerParam
from .param_catalog import CATALOG_ENUMS, CATALOG_NAMES


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors grouped into per-category devices."""
    coordinator: ParadigmaCoordinator = hass.data[DOMAIN][entry.entry_id]
    include_all = entry.options.get(
        CONF_INCLUDE_ALL_PARAMS,
        entry.data.get(CONF_INCLUDE_ALL_PARAMS, True),
    )

    controller_id = entry.unique_id or entry.entry_id
    devices = build_device_infos(controller_id, entry.title, coordinator.data)

    entities: list[ParadigmaSensor] = []
    for param_id, param in sorted(coordinator.data.items()):
        if not include_all and param_id not in KNOWN_PARAMS:
            continue
        category = get_device_category(param_id)
        entities.append(
            ParadigmaSensor(
                coordinator=coordinator,
                controller_id=controller_id,
                device_info=devices[category],
                param_id=param_id,
                initial_param=param,
            )
        )

    async_add_entities(entities)


FACTOR_PRECISION: dict[int, int] = {
    1: 1,   # 0.1
    3: 2,   # 0.01
    5: 3,   # 0.001
    7: 4,   # 0.0001
    9: 5,   # 0.00001
    11: 6,  # 0.000001
    14: 3,  # 0.004
    15: 2,  # 1/36
    16: 2,  # 0.125
    17: 2,  # 1/60
    18: 3,  # 1/3600
}


class ParadigmaSensor(CoordinatorEntity[ParadigmaCoordinator], SensorEntity):
    """Read-only sensor representing a single Paradigma SystaSmartC parameter."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ParadigmaCoordinator,
        controller_id: str,
        device_info: DeviceInfo,
        param_id: int,
        initial_param: ControllerParam,
    ) -> None:
        super().__init__(coordinator)
        self._param_id = param_id
        self._attr_unique_id = f"{controller_id}_param_{param_id}"
        self._attr_device_info = device_info

        meta = KNOWN_PARAMS.get(param_id)
        if meta is not None:
            self._attr_name = meta.name
            self._attr_native_unit_of_measurement = meta.unit
            self._attr_device_class = meta.device_class
            self._attr_state_class = meta.state_class
            if meta.icon:
                self._attr_icon = meta.icon
            self._value_map = (
                meta.value_map
                if meta.value_map is not None
                else CATALOG_ENUMS.get(param_id)
            )
        else:
            catalog_name = CATALOG_NAMES.get(param_id)
            self._attr_name = (
                f"{catalog_name} ({param_id})" if catalog_name else f"Parameter {param_id}"
            )
            self._value_map = CATALOG_ENUMS.get(param_id)
            unit_info = UNIT_MAP.get(initial_param.unit)
            if (
                self._value_map is None
                and unit_info is not None
                and isinstance(initial_param.value, (int, float))
            ):
                self._attr_native_unit_of_measurement = unit_info[0]
                self._attr_device_class = unit_info[1]
                self._attr_state_class = unit_info[2]

        if self._value_map is None and isinstance(initial_param.value, (int, float)):
            self._attr_suggested_display_precision = FACTOR_PRECISION.get(
                initial_param.factor, 0
            )

    @property
    def _param(self) -> ControllerParam | None:
        return self.coordinator.data.get(self._param_id)

    @property
    def available(self) -> bool:
        return super().available and self._param is not None

    @property
    def native_value(self) -> Any:
        param = self._param
        if param is None:
            return None
        val = param.value
        if self._value_map is not None and isinstance(val, int):
            return self._value_map.get(val, str(val))
        return val

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        param = self._param
        if param is None:
            return {}
        attrs: dict[str, Any] = {
            "param_id": param.param_id,
            "param_hex": f"0x{param.param_id:04X}",
            "index": param.index,
            "raw_unit": param.unit,
            "factor": param.factor,
            "status": param.status,
        }
        if self._value_map is not None:
            attrs["raw_value"] = param.value
        if param.lower_limit is not None:
            attrs["min"] = param.lower_limit
        if param.upper_limit is not None:
            attrs["max"] = param.upper_limit
        if param.step_size is not None:
            attrs["step"] = param.step_size
        return attrs
