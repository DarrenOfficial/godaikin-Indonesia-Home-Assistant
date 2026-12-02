"""GO DAIKIN Data Update Coordinator."""

from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    TimestampDataUpdateCoordinator,
    UpdateFailed,
)

from .api import ApiClient
from .auth import AuthClient
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ENERGY_CURRENCY,
    CONF_ENERGY_RATE,
    DEFAULT_ENERGY_CURRENCY,
    DEFAULT_ENERGY_RATE,
    ENERGY_STORAGE_KEY,
    ENERGY_STORAGE_VERSION,
)
from .energy import EnergyMeter
from .types import Aircond, UniqueID

if TYPE_CHECKING:
    from .mold_proof import MoldProofManager

_LOGGER = logging.getLogger(__name__)


class GodaikinDataUpdateCoordinator(
    TimestampDataUpdateCoordinator[dict[UniqueID, Aircond]]
):
    """Class to manage fetching GO DAIKIN data."""

    def __init__(
        self,
        hass: HomeAssistant,
        api_client: ApiClient,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        self.api = api_client
        self.energy = EnergyMeter(
            rate=config_entry.options.get(CONF_ENERGY_RATE, DEFAULT_ENERGY_RATE)
        )
        self.currency: str = config_entry.options.get(
            CONF_ENERGY_CURRENCY, DEFAULT_ENERGY_CURRENCY
        )
        self._energy_store: Store[dict[str, Any]] = Store(
            hass, ENERGY_STORAGE_VERSION, ENERGY_STORAGE_KEY
        )
        self.mold_proof: MoldProofManager | None = None

        super().__init__(
            hass,
            _LOGGER,
            name="GO DAIKIN",
            update_interval=timedelta(seconds=7),  # matches GO DAIKIN Android app
            config_entry=config_entry,
        )

    async def _async_update_data(self) -> dict[UniqueID, Aircond]:
        """Fetch data from GO DAIKIN API."""
        try:
            airconds = await self.api.get_airconds()

            # Meter Energy, on-time and cost since the previous Poll.
            utc_now, local_now = dt_util.utcnow(), dt_util.now()
            for aircond in airconds:
                is_on = aircond.is_connected and aircond.is_on
                # Sta_ODPwrCon keeps its last value after the unit is switched
                # off (seen: 1134 W with Set_OnOff=0 and Sta_CpOnOff=0), so only
                # count it while the unit is on and its compressor is running.
                compressor_running = bool(aircond.shadowState.Sta_CpOnOff)
                self.energy.sample(
                    aircond.unique_id,
                    power_w=(
                        aircond.shadowState.Sta_ODPwrCon
                        if is_on and compressor_running
                        else 0
                    ),
                    is_on=is_on,
                    utc_now=utc_now,
                    local_now=local_now,
                )
            self._energy_store.async_delay_save(self.energy.to_dict, 60)

            # Dump full shadow state each poll to help diagnose unexpected
            # state changes (e.g. an AC turning off from a timer/schedule).
            # Guarded so asdict() only runs when debug logging is enabled.
            if self.logger.isEnabledFor(logging.DEBUG):
                for aircond in airconds:
                    self.logger.debug(
                        "Shadow state for %s (%s): %s",
                        aircond.ACName,
                        aircond.unique_id,
                        asdict(aircond.shadowState),
                    )

            return {aircond.unique_id: aircond for aircond in airconds}
        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err

    async def async_load_energy(self) -> None:
        """Restore the energy meters saved before the last shutdown."""
        self.energy.load(await self._energy_store.async_load())

    async def async_save_energy(self) -> None:
        """Save the energy meters now (on unload)."""
        await self._energy_store.async_save(self.energy.to_dict())

    def get_energy_usage(self, unique_id: UniqueID) -> float:
        """Get energy usage for an air conditioner."""
        return self.energy.total(unique_id).kwh
