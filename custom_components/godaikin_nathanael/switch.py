"""Switch platform for GO DAIKIN integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import features
from .const import DOMAIN
from .coordinator import GodaikinDataUpdateCoordinator
from .entity import GodaikinEntity
from .types import Aircond, UniqueID

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GO DAIKIN switch entities from a config entry."""
    coordinator: GodaikinDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SwitchEntity] = [
        GodaikinMoldProofSwitch(coordinator, unique_id)
        for unique_id in coordinator.data.keys()
    ]
    entities.extend(
        GodaikinStreamerSwitch(coordinator, unique_id)
        for unique_id in coordinator.data.keys()
        if coordinator.data[unique_id].shadowState.Ena_Streamer
    )
    for unique_id in coordinator.data.keys():
        shadow = coordinator.data[unique_id].shadowState
        entities.extend(
            GodaikinFeatureSwitch(coordinator, unique_id, feature)
            for feature in FEATURE_SWITCHES
            if getattr(shadow, feature.enable_field, 0)
        )
        if shadow.Ena_IntEye:
            entities.append(GodaikinIntelligentEyeSwitch(coordinator, unique_id))
        if shadow.Ena_LRSwing:
            entities.append(Godaikin3DAirflowSwitch(coordinator, unique_id))

    async_add_entities(entities)


@dataclass(frozen=True)
class FeatureSwitchDescription:
    """An on/off shadowState feature gated by its Ena_* capability flag.

    ``key`` is the unique-id suffix and must never change once shipped.
    """

    key: str
    label: str
    enable_field: str
    set_field: str
    icon: str
    entity_category: EntityCategory | None = None


FEATURE_SWITCHES: tuple[FeatureSwitchDescription, ...] = (
    FeatureSwitchDescription(
        key="powerful",
        label="Powerful",
        enable_field="Ena_Turbo",
        set_field="Set_Turbo",
        icon="mdi:rocket-launch",
    ),
    FeatureSwitchDescription(
        key="silent",
        label="Silent",
        enable_field="Ena_Silent",
        set_field="Set_Silent",
        icon="mdi:volume-off",
    ),
    FeatureSwitchDescription(
        key="mold_suppression",
        label="Smart Anti-Mould",
        enable_field="Ena_MoSupp",
        set_field="Set_MoSupp",
        icon="mdi:virus-off",
    ),
    FeatureSwitchDescription(
        key="auto_coil_clean",
        label="Auto Coil Clean",
        enable_field="Ena_ACoilCln",
        set_field="Set_ACoilCln",
        icon="mdi:autorenew",
    ),
    FeatureSwitchDescription(
        key="icoolx",
        label="Smart Humid",
        enable_field="Ena_Icoolx",
        set_field="Set_Icoolx",
        icon="mdi:water-percent",
    ),
    FeatureSwitchDescription(
        key="outdoor_quiet",
        label="Outdoor Quiet",
        enable_field="Ena_ODQuiet",
        set_field="Set_ODQuiet",
        icon="mdi:volume-low",
    ),
    # Turning this on makes the unit switch its swing off, and it doesn't
    # restore the swing afterwards.
    FeatureSwitchDescription(
        key="comfort_airflow",
        label="Comfort Airflow",
        enable_field="Ena_CFAir",
        set_field="Set_CFAir",
        icon="mdi:weather-windy",
    ),
    FeatureSwitchDescription(
        key="intelligent_eye_notification",
        label="Intelligent Eye Notification",
        enable_field="Ena_IntEye",
        set_field="Set_IntEyeNotif",
        icon="mdi:bell-outline",
        entity_category=EntityCategory.CONFIG,
    ),
    FeatureSwitchDescription(
        key="smart_care",
        label="Smart Care",
        enable_field="Ena_SmPerDiag",
        set_field="Set_SmPerDiag",
        icon="mdi:stethoscope",
    ),
    # Runs a cleaning cycle of 1.5 to 2 hours; any other Command ends it.
    FeatureSwitchDescription(
        key="coil_clean",
        label="Coil Clean",
        enable_field="Ena_CoilCln",
        set_field="Set_CoilCln",
        icon="mdi:shimmer",
    ),
)


class GodaikinFeatureSwitch(
    CoordinatorEntity[GodaikinDataUpdateCoordinator], SwitchEntity
):
    """Generic on/off switch for a Set_* field the unit advertises via Ena_*."""

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
        feature: FeatureSwitchDescription,
    ) -> None:
        """Initialize the feature switch."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self._feature = feature
        self._attr_unique_id = f"{unique_id}_{feature.key}"
        self._attr_name = f"{coordinator.data[unique_id].ACName} {feature.label}"
        self._attr_icon = feature.icon
        self._attr_entity_category = feature.entity_category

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
        """Return true if the feature is on."""
        return bool(getattr(self.aircond.shadowState, self._feature.set_field, 0))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the feature on."""
        await self.coordinator.api.send(
            self._unique_id,
            features.feature_on(self.aircond.shadowState, self._feature.set_field),
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the feature off."""
        await self.coordinator.api.send(self._unique_id, {self._feature.set_field: 0})
        await self.coordinator.async_request_refresh()


class GodaikinIntelligentEyeSwitch(GodaikinEntity, SwitchEntity):
    """Intelligent Eye's energy saving while nobody is in the room."""

    _attr_icon = "mdi:eye"

    def __init__(
        self, coordinator: GodaikinDataUpdateCoordinator, unique_id: UniqueID
    ) -> None:
        """Initialize the switch."""
        super().__init__(
            coordinator, unique_id, "intelligent_eye", "Intelligent Eye Energy Saving"
        )

    @property
    def is_on(self) -> bool:
        """Return true if energy saving is on."""
        return features.eye_saving(self.shadow)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn energy saving on."""
        await self._send(features.eye_payload(self.shadow, saving=True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn energy saving off."""
        await self._send(features.eye_payload(self.shadow, saving=False))


class Godaikin3DAirflowSwitch(GodaikinEntity, SwitchEntity):
    """Vertical and horizontal swing together."""

    _attr_icon = "mdi:arrow-all"

    def __init__(
        self, coordinator: GodaikinDataUpdateCoordinator, unique_id: UniqueID
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, unique_id, "airflow_3d", "3D Airflow")

    @property
    def is_on(self) -> bool:
        """Return true if both swings are on."""
        return features.is_3d_airflow(self.shadow)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn both swings on."""
        await self._send(features.airflow_3d_payload(self.shadow, on=True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn both swings off."""
        await self._send(features.airflow_3d_payload(self.shadow, on=False))


class GodaikinStreamerSwitch(
    CoordinatorEntity[GodaikinDataUpdateCoordinator], SwitchEntity
):
    """Representation of GO DAIKIN Streamer (air purification) switch."""

    _attr_icon = "mdi:air-purifier"

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the streamer switch."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self._attr_unique_id = f"{unique_id}_streamer"

    @property
    def aircond(self) -> Aircond:
        """Return the air conditioner data."""
        return self.coordinator.data[self._unique_id]

    @property
    def name(self) -> str:
        """Return the name of the entity."""
        return f"{self.aircond.ACName} Streamer"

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
        """Return true if the streamer is on."""
        return bool(self.aircond.shadowState.Set_Streamer)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the streamer on."""
        await self.coordinator.api.set_streamer(self._unique_id, on=True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the streamer off."""
        await self.coordinator.api.set_streamer(self._unique_id, on=False)
        await self.coordinator.async_request_refresh()


class GodaikinMoldProofSwitch(
    CoordinatorEntity[GodaikinDataUpdateCoordinator], SwitchEntity
):
    """Representation of GO DAIKIN mold-proof switch."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:air-filter"

    def __init__(
        self,
        coordinator: GodaikinDataUpdateCoordinator,
        unique_id: UniqueID,
    ) -> None:
        """Initialize the mold-proof switch."""
        super().__init__(coordinator)
        self._unique_id = unique_id
        self._attr_unique_id = f"{unique_id}_mold_proof"
        self._attr_name = f"{coordinator.data[unique_id].ACName} Mold-proof"

    @property
    def device_info(self):
        """Return device information about this entity."""
        return {
            "identifiers": {(DOMAIN, self._unique_id)},
        }

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            self.coordinator.last_update_success
            and self.coordinator.data[self._unique_id].is_connected
        )

    @property
    def is_on(self) -> bool:
        """Return true if mold-proof is enabled."""
        if not self.coordinator.mold_proof:
            return False
        return self.coordinator.mold_proof.is_enabled(self._unique_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra state attributes."""
        if not self.coordinator.mold_proof:
            return {}

        attrs = {}
        if self.coordinator.mold_proof.is_active(self._unique_id):
            attrs["status"] = "active"
            remaining = self.coordinator.mold_proof.get_remaining_time(self._unique_id)
            attrs["remaining_seconds"] = remaining
            attrs["remaining_minutes"] = round(remaining / 60, 1)
        else:
            attrs["status"] = "idle"

        return attrs

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable mold-proof for this device."""
        if self.coordinator.mold_proof:
            await self.coordinator.mold_proof.set_enabled(self._unique_id, True)
            self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable mold-proof for this device."""
        if self.coordinator.mold_proof:
            await self.coordinator.mold_proof.set_enabled(self._unique_id, False)
            self.async_write_ha_state()
