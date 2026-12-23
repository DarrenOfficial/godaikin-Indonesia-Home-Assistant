"""Quick timers: turn a unit on or off once, after a number of minutes.

The GO DAIKIN app keeps its timers in the cloud. These run in Home Assistant
instead, so they also work when the unit is only reachable locally.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, TIMERS_STORAGE_KEY, TIMERS_STORAGE_VERSION
from .types import UniqueID

if TYPE_CHECKING:
    from .coordinator import GodaikinDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

TIMER_OFF = "off"
TIMER_ON = "on"

# A timer that ended while Home Assistant was down still acts if this recent.
MAX_LATE = timedelta(minutes=15)
RETRY_DELAY = timedelta(minutes=1)
MAX_ATTEMPTS = 5


@dataclass
class QuickTimer:
    """One running timer."""

    minutes: int
    ends_at: datetime
    cancel: Callable[[], None] | None = None
    attempts: int = 0


class QuickTimers:
    """The running timers of every unit."""

    def __init__(
        self, hass: HomeAssistant, coordinator: GodaikinDataUpdateCoordinator
    ) -> None:
        """Initialize the timers."""
        self._hass = hass
        self._coordinator = coordinator
        self._timers: dict[tuple[UniqueID, str], QuickTimer] = {}
        self._store: Store[list[dict[str, Any]]] = Store(
            hass, TIMERS_STORAGE_VERSION, TIMERS_STORAGE_KEY
        )

    def get(self, unique_id: UniqueID, action: str) -> QuickTimer | None:
        """Return the running timer, if any."""
        return self._timers.get((unique_id, action))

    async def async_load(self) -> None:
        """Resume the timers that were running before a restart."""
        now = dt_util.utcnow()
        for item in await self._store.async_load() or []:
            ends_at = datetime.fromisoformat(item["ends_at"])
            if now - ends_at > MAX_LATE:
                _LOGGER.warning(
                    "Timer to turn %s %s ended at %s while Home Assistant was not "
                    "running; ignoring it",
                    item["action"],
                    item["unique_id"],
                    ends_at,
                )
                continue
            timer = QuickTimer(minutes=item["minutes"], ends_at=ends_at)
            self._timers[(UniqueID(item["unique_id"]), item["action"])] = timer

    def start(self) -> None:
        """Schedule the loaded timers, once the climate entities exist."""
        for key, timer in self._timers.items():
            self._schedule(key, timer, timer.ends_at)

    def stop(self) -> None:
        """Stop without forgetting the timers, so they resume on the next load."""
        for timer in self._timers.values():
            if timer.cancel:
                timer.cancel()
                timer.cancel = None

    async def async_set(self, unique_id: UniqueID, action: str, minutes: int) -> None:
        """Start or replace a timer; 0 minutes cancels it."""
        key = (unique_id, action)
        old = self._timers.pop(key, None)
        if old and old.cancel:
            old.cancel()
        if minutes > 0:
            ends_at = dt_util.utcnow() + timedelta(minutes=minutes)
            timer = self._timers[key] = QuickTimer(minutes=minutes, ends_at=ends_at)
            self._schedule(key, timer, ends_at)
        await self._async_changed()

    def _schedule(
        self, key: tuple[UniqueID, str], timer: QuickTimer, when: datetime
    ) -> None:
        async def _fire(_now: datetime) -> None:
            await self._async_fire(key, timer)

        timer.cancel = async_track_point_in_utc_time(self._hass, _fire, when)

    async def _async_fire(self, key: tuple[UniqueID, str], timer: QuickTimer) -> None:
        unique_id, action = key
        timer.cancel = None
        timer.attempts += 1
        try:
            entity_id = er.async_get(self._hass).async_get_entity_id(
                "climate", DOMAIN, unique_id
            )
            if entity_id is None:
                raise RuntimeError("its climate entity doesn't exist")
            state = self._hass.states.get(entity_id)
            if state is None or state.state == "unavailable":
                # Home Assistant silently skips actions on unavailable entities.
                raise RuntimeError("the unit is unavailable")
            # Through the climate entity, so turning off also starts Mold-proof.
            await self._hass.services.async_call(
                "climate", f"turn_{action}", {"entity_id": entity_id}, blocking=True
            )
        except Exception as err:  # noqa: BLE001 - try again, whatever it was
            if self._timers.get(key) is not timer:
                return  # replaced or cancelled meanwhile
            if timer.attempts < MAX_ATTEMPTS:
                _LOGGER.warning(
                    "Timer could not turn %s %s (%s); trying again in a minute",
                    action,
                    unique_id,
                    err,
                )
                self._schedule(key, timer, dt_util.utcnow() + RETRY_DELAY)
                return
            _LOGGER.error(
                "Timer could not turn %s %s, giving up: %s", action, unique_id, err
            )
        if self._timers.get(key) is timer:
            del self._timers[key]
            await self._async_changed()

    async def _async_changed(self) -> None:
        await self._store.async_save(
            [
                {
                    "unique_id": unique_id,
                    "action": action,
                    "minutes": timer.minutes,
                    "ends_at": timer.ends_at.isoformat(),
                }
                for (unique_id, action), timer in self._timers.items()
            ]
        )
        self._coordinator.async_update_listeners()
