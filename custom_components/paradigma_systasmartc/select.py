"""Select platform for end-user settings on Paradigma SystaSmartC."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, TYPE_SIZES, get_device_category
from .coordinator import ParadigmaCoordinator, build_device_infos
from .etp_client import ControllerParam
from .param_catalog import CATALOG_ENUMS


@dataclass(frozen=True)
class SelectSpec:
    """Definition of an end-user writable select parameter."""

    param_id: int
    name: str
    icon: str | None = None


# Curated end-user select settings (no installer/system parameters)
ENDUSER_SELECTS: tuple[SelectSpec, ...] = (
    SelectSpec(1, "Betriebsart", "mdi:thermostat"),
    SelectSpec(11, "Programm Zone 1", "mdi:calendar-clock"),
    SelectSpec(20, "Programm Zone 2", "mdi:calendar-clock"),
    SelectSpec(16, "Niveau Dauerbetrieb (Zone 1)", "mdi:thermometer-lines"),
    SelectSpec(25, "Niveau Dauerbetrieb (Zone 2)", "mdi:thermometer-lines"),
    SelectSpec(17, "Niveau Abwesend (Zone 1)", "mdi:home-export-outline"),
    SelectSpec(26, "Niveau Abwesend (Zone 2)", "mdi:home-export-outline"),
    SelectSpec(2057, "Niveau Warmwasser (Zone 1)", "mdi:water-thermometer"),
    SelectSpec(2063, "Niveau Warmwasser (Zone 2)", "mdi:water-thermometer"),
    SelectSpec(8199, "Solarvorrang", "mdi:solar-power"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up end-user select entities for active controller parameters."""
    coordinator: ParadigmaCoordinator = hass.data[DOMAIN][entry.entry_id]
    controller_id = entry.unique_id or entry.entry_id
    devices = build_device_infos(controller_id, entry.title, coordinator.data)

    entities: list[ParadigmaSelect] = []
    for spec in ENDUSER_SELECTS:
        param = coordinator.data.get(spec.param_id)
        value_map = CATALOG_ENUMS.get(spec.param_id)
        if param is None or param.vtype not in TYPE_SIZES or not value_map:
            continue
        category = get_device_category(spec.param_id)
        entities.append(
            ParadigmaSelect(
                coordinator=coordinator,
                controller_id=controller_id,
                device_info=devices[category],
                spec=spec,
                value_map=value_map,
            )
        )

    async_add_entities(entities)


class ParadigmaSelect(CoordinatorEntity[ParadigmaCoordinator], SelectEntity):
    """Writable end-user select entity for Paradigma SystaSmartC."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ParadigmaCoordinator,
        controller_id: str,
        device_info: DeviceInfo,
        spec: SelectSpec,
        value_map: dict[int, str],
    ) -> None:
        super().__init__(coordinator)
        self._param_id = spec.param_id
        self._value_map = value_map
        self._label_to_key = {label: key for key, label in value_map.items()}
        self._attr_unique_id = f"{controller_id}_select_{spec.param_id}"
        self._attr_name = spec.name
        self._attr_device_info = device_info
        self._attr_options = list(value_map.values())
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def _param(self) -> ControllerParam | None:
        return self.coordinator.data.get(self._param_id)

    @property
    def available(self) -> bool:
        return super().available and self._param is not None

    @property
    def current_option(self) -> str | None:
        param = self._param
        if param is None or not isinstance(param.value, int):
            return None
        return self._value_map.get(param.value)

    async def async_select_option(self, option: str) -> None:
        raw_key = self._label_to_key.get(option)
        if raw_key is None:
            raise HomeAssistantError(f"Ungültige Auswahl '{option}' für {self._attr_name}.")
        await self.coordinator.async_write_param(self._param_id, raw_key)
