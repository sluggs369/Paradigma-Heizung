"""Button platform for end-user one-shot actions on Paradigma SystaSmartC."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, TYPE_SIZES, get_device_category
from .coordinator import ParadigmaCoordinator, build_device_infos
from .etp_client import ControllerParam


@dataclass(frozen=True)
class ButtonSpec:
    """Definition of an end-user one-shot trigger parameter."""

    param_id: int
    name: str
    press_value: int = 1
    icon: str | None = None


# Curated end-user trigger actions (no service/reset buttons)
ENDUSER_BUTTONS: tuple[ButtonSpec, ...] = (
    ButtonSpec(2052, "Warmwasser einmalig erwärmen (Zone 1)", 1, "mdi:water-boiler-alert"),
    ButtonSpec(2058, "Warmwasser einmalig erwärmen (Zone 2)", 1, "mdi:water-boiler-alert"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up end-user button entities for active controller parameters."""
    coordinator: ParadigmaCoordinator = hass.data[DOMAIN][entry.entry_id]
    controller_id = entry.unique_id or entry.entry_id
    devices = build_device_infos(controller_id, entry.title, coordinator.data)

    entities: list[ParadigmaButton] = []
    for spec in ENDUSER_BUTTONS:
        param = coordinator.data.get(spec.param_id)
        if param is None or param.vtype not in TYPE_SIZES:
            continue
        category = get_device_category(spec.param_id)
        entities.append(
            ParadigmaButton(
                coordinator=coordinator,
                controller_id=controller_id,
                device_info=devices[category],
                spec=spec,
            )
        )

    async_add_entities(entities)


class ParadigmaButton(CoordinatorEntity[ParadigmaCoordinator], ButtonEntity):
    """Writable end-user button entity for Paradigma SystaSmartC."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ParadigmaCoordinator,
        controller_id: str,
        device_info: DeviceInfo,
        spec: ButtonSpec,
    ) -> None:
        super().__init__(coordinator)
        self._spec = spec
        self._param_id = spec.param_id
        self._attr_unique_id = f"{controller_id}_button_{spec.param_id}"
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

    async def async_press(self) -> None:
        await self.coordinator.async_write_param(self._param_id, self._spec.press_value)
