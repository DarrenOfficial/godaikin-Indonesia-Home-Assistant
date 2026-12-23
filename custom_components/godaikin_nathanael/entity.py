"""Shared base for GO DAIKIN entities."""

from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .features import Payload
from .types import ShadowState, UniqueID


class GodaikinEntity(CoordinatorEntity[GodaikinDataUpdateCoordinator]):
    """An entity of one air conditioner.

    ``key`` is the unique-id suffix and must never change once shipped.
    """

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
        key: str,
        label: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self._attr_unique_id = f"{unique_id}_{key}"
        self._attr_name = f"{coordinator.data[unique_id].ACName} {label}"
        self._attr_device_info = {"identifiers": {(DOMAIN, unique_id)}}

    @property
    def shadow(self) -> ShadowState:
        """Return the unit's settings and readings."""
        return self.coordinator.data[self._unique_id].shadowState

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            self.coordinator.last_update_success
            and self.coordinator.data[self._unique_id].is_connected
        )

    async def _send(self, payload: Payload) -> None:
        """Send a Command and show its result."""
        await self.coordinator.api.send(self._unique_id, payload)
        await self.coordinator.async_request_refresh()
