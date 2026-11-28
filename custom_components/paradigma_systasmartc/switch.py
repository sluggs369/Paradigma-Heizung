"""Switch platform for end-user boolean settings on Paradigma SystaSmartC."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, TYPE_SIZES, get_device_category
from .coordinator import ParadigmaCoordinator, build_device_infos
from .etp_client import ControllerParam


@dataclass(frozen=True)
class SwitchSpec:
    """Definition of an end-user writable boolean parameter."""

    param_id: int
    name: str
    icon: str | None = None


# Curated end-user switch settings (no installer/system parameters)
ENDUSER_SWITCHES: tuple[SwitchSpec, ...] = (
    SwitchSpec(2, "Programm aller Zonen gleich", "mdi:sync"),
    SwitchSpec(2053, "Warmwasser wie Heizung (Zone 1)", "mdi:water-sync"),
    SwitchSpec(2059, "Warmwasser wie Heizung (Zone 2)", "mdi:water-sync"),
    SwitchSpec(2081, "Zone 1 bestimmt Warmwasser", "mdi:water-boiler"),
    SwitchSpec(2082, "Warmwasservorrang", "mdi:priority-high"),
    SwitchSpec(4102, "Zirkulation wie Warmwasser (Zone 1)", "mdi:pump"),
    SwitchSpec(4105, "Zirkulation wie Warmwasser (Zone 2)", "mdi:pump"),
    SwitchSpec(4112, "Taster Zirkulation", "mdi:water-pump"),
    SwitchSpec(6418, "Überschusswärme abführen (HK1)", "mdi:radiator"),
    SwitchSpec(6419, "Überschusswärme abführen (HK2)", "mdi:radiator"),
    SwitchSpec(24611, "Smarthome regelt Heizkreise", "mdi:home-automation"),
    SwitchSpec(24612, "Smarthome regelt Warmwasser", "mdi:home-automation"),
    SwitchSpec(24613, "Smarthome aktiv", "mdi:home-automation"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up end-user switch entities for active controller parameters."""
    coordinator: ParadigmaCoordinator = hass.data[DOMAIN][entry.entry_id]
    controller_id = entry.unique_id or entry.entry_id
    devices = build_device_infos(controller_id, entry.title, coordinator.data)

    entities: list[ParadigmaSwitch] = []
    for spec in ENDUSER_SWITCHES:
        param = coordinator.data.get(spec.param_id)
        if param is None or param.vtype not in TYPE_SIZES:
            continue
        category = get_device_category(spec.param_id)
        entities.append(
            ParadigmaSwitch(
                coordinator=coordinator,
                controller_id=controller_id,
                device_info=devices[category],
                spec=spec,
            )
        )

    async_add_entities(entities)


class ParadigmaSwitch(CoordinatorEntity[ParadigmaCoordinator], SwitchEntity):
    """Writable end-user switch entity for Paradigma SystaSmartC."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ParadigmaCoordinator,
        controller_id: str,
        device_info: DeviceInfo,
        spec: SwitchSpec,
    ) -> None:
        super().__init__(coordinator)
        self._param_id = spec.param_id
        self._attr_unique_id = f"{controller_id}_switch_{spec.param_id}"
        self._attr_name = spec.name
        self._attr_device_info = device_info
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def _param(self) -> ControllerParam | None:
        return self.coordinator.data.get(self._param_id)

    @property
    def available(self) -> bool:
        return super().available and self._param is not None

    @property
    def is_on(self) -> bool | None:
        param = self._param
        if param is None or param.value is None:
            return None
        return bool(param.value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_write_param(self._param_id, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_write_param(self._param_id, 0)
