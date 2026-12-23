"""Select platform for GO DAIKIN integration."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import features
from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .entity import GodaikinEntity
from .types import UniqueID

LOW_WATT_OPTIONS = ["off", "level_1", "level_2"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GO DAIKIN select entities from a config entry."""
    coordinator: GodaikinDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SelectEntity] = []
    for unique_id, aircond in coordinator.data.items():
        if aircond.shadowState.Ena_MDemand:
            entities.append(GodaikinLowWattSelect(coordinator, unique_id))
        if aircond.shadowState.Ena_IntEye:
            entities.append(GodaikinEyeAirflowSelect(coordinator, unique_id))
    async_add_entities(entities)


class GodaikinLowWattSelect(GodaikinEntity, SelectEntity):
    """Low Watt: limits how much power the unit may use."""

    _attr_icon = "mdi:lightning-bolt-outline"
    _attr_translation_key = "low_watt"

    def __init__(
        self, coordinator: GodaikinDataUpdateCoordinator, unique_id: UniqueID
    ) -> None:
        """Initialize the select."""
        super().__init__(coordinator, unique_id, "low_watt", "Low Watt")
        levels = min(self.shadow.Ena_MDemand, 2)
        self._attr_options = LOW_WATT_OPTIONS[: levels + 1]

    @property
    def current_option(self) -> str | None:
        """Return the active level."""
        level = self.shadow.Set_MDemand
        return self.options[level] if level < len(self.options) else None

    async def async_select_option(self, option: str) -> None:
        """Set the level."""
        level = self.options.index(option)
        if not level:
            await self._send({"Set_MDemand": 0})
            return
        if not features.allows_mode(self.shadow, "low_watt_1"):
            raise ServiceValidationError("Low Watt only works in Cool and Dry mode")
        await self._send(features.feature_on(self.shadow, "Set_MDemand", level))


class GodaikinEyeAirflowSelect(GodaikinEntity, SelectEntity):
    """Which way Intelligent Eye steers the airflow."""

    _attr_icon = "mdi:account-arrow-right"
    _attr_translation_key = "intelligent_eye_airflow"
    _attr_options = features.EYE_AIRFLOWS

    def __init__(
        self, coordinator: GodaikinDataUpdateCoordinator, unique_id: UniqueID
    ) -> None:
        """Initialize the select."""
        super().__init__(
            coordinator,
            unique_id,
            "intelligent_eye_airflow",
            "Intelligent Eye Airflow",
        )

    @property
    def current_option(self) -> str | None:
        """Return the airflow direction."""
        return features.eye_airflow(self.shadow)

    async def async_select_option(self, option: str) -> None:
        """Set the airflow direction."""
        await self._send(features.eye_payload(self.shadow, airflow=option))
