"""Binary sensor platform for GO DAIKIN integration."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .types import Aircond, UniqueID


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GO DAIKIN binary sensor entities from a config entry."""
    coordinator: GodaikinDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[BinarySensorEntity] = [
        GodaikinCompressorRunningSensor(coordinator, unique_id)
        for unique_id in coordinator.data.keys()
    ]
    entities.extend(
        GodaikinCoilCleaningSensor(coordinator, unique_id)
        for unique_id in coordinator.data.keys()
        if coordinator.data[unique_id].shadowState.Ena_CoilCln
        or coordinator.data[unique_id].shadowState.Ena_ACoilCln
    )
    async_add_entities(entities)


class GodaikinCompressorRunningSensor(
    CoordinatorEntity[GodaikinDataUpdateCoordinator], BinarySensorEntity
):
    """Compressor running indicator for GO DAIKIN air conditioner."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the compressor running sensor."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self._attr_unique_id = f"{unique_id}_compressor_running"
        self._attr_name = f"{coordinator.data[unique_id].ACName} Compressor Running"

    @property
    def aircond(self) -> Aircond:
        """Return the air conditioner data."""
        return self.coordinator.data[self._unique_id]

    @property
    def device_info(self):
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self._unique_id)},
        }

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self.coordinator.last_update_success and self.aircond.is_connected

    @property
    def is_on(self) -> bool:
        """Return true if the compressor is running."""
        return bool(self.aircond.shadowState.Sta_CpOnOff)


class GodaikinCoilCleaningSensor(GodaikinCompressorRunningSensor):
    """Indicates an indoor coil cleaning cycle is in progress (Sta_CoilCln)."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:spray-bottle"

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the coil cleaning sensor."""
        super().__init__(coordinator, unique_id)
        self._attr_unique_id = f"{unique_id}_coil_cleaning"
        self._attr_name = f"{coordinator.data[unique_id].ACName} Coil Cleaning"

    @property
    def is_on(self) -> bool:
        """Return true if a coil cleaning cycle is running."""
        return bool(self.aircond.shadowState.Sta_CoilCln)
