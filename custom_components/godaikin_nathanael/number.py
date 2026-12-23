"""Number platform for GO DAIKIN integration: the quick timers."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .entity import GodaikinEntity
from .quick_timer import TIMER_OFF, TIMER_ON
from .types import UniqueID


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GO DAIKIN number entities from a config entry."""
    coordinator: GodaikinDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        GodaikinQuickTimer(coordinator, unique_id, action)
        for unique_id in coordinator.data
        for action in (TIMER_OFF, TIMER_ON)
    )


class GodaikinQuickTimer(GodaikinEntity, NumberEntity):
    """Turns the unit off (or on) after a number of minutes. 0 means no timer."""

    _attr_native_min_value = 0
    _attr_native_max_value = 1440
    _attr_native_step = 5
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
        action: str,
    ) -> None:
        """Initialize the timer."""
        super().__init__(
            coordinator, unique_id, f"timer_{action}", f"Turn {action.title()} In"
        )
        self._action = action
        self._attr_icon = f"mdi:timer{'-off' if action == TIMER_OFF else ''}-outline"

    @property
    def native_value(self) -> int:
        """Return the minutes the running timer was set to."""
        timer = self.coordinator.quick_timers.get(self._unique_id, self._action)
        return timer.minutes if timer else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return when the timer ends."""
        timer = self.coordinator.quick_timers.get(self._unique_id, self._action)
        return {"ends_at": timer.ends_at.isoformat() if timer else None}

    async def async_set_native_value(self, value: float) -> None:
        """Start, replace or (with 0) cancel the timer."""
        await self.coordinator.quick_timers.async_set(
            self._unique_id, self._action, int(value)
        )
