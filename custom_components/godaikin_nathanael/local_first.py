"""
Client that talks to units over the local network, with the cloud as backup.

The cloud is still needed once, to learn which units the account has and their
encryption keys. Those are cached (see export_cache), so later starts work
without internet. After that the cloud is read rarely while every unit answers
locally, and on every Poll while one doesn't.

This module has no Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
import ipaddress
import logging
import time
from typing import Any

from . import local
from .api import ApiClient
from .auth import AuthClient
from .types import Aircond, UniqueID

_LOGGER = logging.getLogger(__name__)

SOURCE_LOCAL = "local"
SOURCE_CLOUD = "cloud"

# Tolerated local failures in a row before a unit falls back to the cloud.
MAX_LOCAL_FAILURES = 3
# How often to look for a unit again that doesn't answer locally.
LOCAL_RETRY_SECONDS = 60
# How often to read the cloud when: every unit answers locally with readings /
# a unit answers locally but without readings / a unit doesn't answer locally.
CLOUD_IDLE_SECONDS = 600
CLOUD_READINGS_SECONDS = 60
CLOUD_ACTIVE_SECONDS = 7
# How long to leave the cloud alone after an error (longer when every unit
# answers locally, because waiting for a dead connection delays the Poll).
CLOUD_ERROR_SECONDS = 30
CLOUD_ERROR_IDLE_SECONDS = 300


@dataclass
class Unit:
    """What we know about one air conditioner."""

    metadata: dict[str, Any]
    key: str = ""
    host: str | None = None
    cloud_state: dict[str, Any] = field(default_factory=dict)
    local_state: dict[str, Any] = field(default_factory=dict)
    source: str | None = None
    has_local_readings: bool = False
    failures: int = 0
    next_local_try: float = 0.0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def thing_name(self) -> str:
        return self.metadata["ThingName"]

    @property
    def name(self) -> str:
        return self.metadata.get("ACName") or self.thing_name

    def to_aircond(self) -> Aircond:
        if self.source == SOURCE_LOCAL:
            state = {**self.cloud_state, **self.local_state}
        else:
            state = {**self.local_state, **self.cloud_state}
        if self.source is None:
            state["eventType"] = "disconnected"
        state["key"] = self.key
        return Aircond.from_api({**self.metadata, "shadowState": state})


def parse_hosts(text: str) -> list[str]:
    """Split a comma-separated list of IP addresses. Raises ValueError."""
    return [
        str(ipaddress.ip_address(part.strip()))
        for part in text.split(",")
        if part.strip()
    ]


class LocalFirstClient(ApiClient):
    """ApiClient that prefers the local network for both Polls and Commands."""

    def __init__(
        self,
        auth: AuthClient,
        hosts: list[str] | None = None,
        port: int = local.LOCAL_PORT,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(auth)
        self._hosts = hosts or []
        self._port = port
        self._clock = clock
        self._units: dict[UniqueID, Unit] = {}
        self._next_cloud = 0.0
        self._last_cloud_ok: float | None = None

    # --- cache -----------------------------------------------------------------

    def export_cache(self) -> dict[str, Any]:
        """What must be remembered to reach the units without the cloud."""
        return {
            uid: {"metadata": u.metadata, "key": u.key, "host": u.host}
            for uid, u in self._units.items()
        }

    def load_cache(self, data: dict[str, Any] | None) -> None:
        for uid, item in (data or {}).items():
            self._units[UniqueID(uid)] = Unit(
                metadata=item["metadata"], key=item["key"], host=item["host"]
            )

    def source(self, unique_id: UniqueID) -> str | None:
        """Whether the unit is currently reached locally or through the cloud."""
        unit = self._units.get(unique_id)
        return unit.source if unit else None

    # --- Poll ------------------------------------------------------------------

    async def get_airconds(self) -> list[Aircond]:
        await self._poll_local(list(self._units.values()))

        cloud_error: Exception | None = None
        if self._cloud_due():
            try:
                new_units = await self._poll_cloud()
            except Exception as err:  # noqa: BLE001 - the local network may do
                cloud_error = err
                all_local = bool(self._units) and all(
                    unit.source == SOURCE_LOCAL for unit in self._units.values()
                )
                self._next_cloud = self._clock() + (
                    CLOUD_ERROR_IDLE_SECONDS if all_local else CLOUD_ERROR_SECONDS
                )
                _LOGGER.debug("Cloud Poll failed: %r", err)
            else:
                await self._poll_local(new_units)

        for unit in self._units.values():
            if unit.source == SOURCE_CLOUD and not self._cloud_is_fresh():
                unit.source = None
        if not any(unit.source for unit in self._units.values()):
            if cloud_error:
                raise cloud_error
            if self._units:
                raise ConnectionError("no unit answers locally or through the cloud")

        airconds = [unit.to_aircond() for unit in self._units.values()]
        self.airconds_by_unique_id = {a.unique_id: a for a in airconds}
        return airconds

    def _cloud_is_fresh(self) -> bool:
        """Whether cloud data is recent enough to show (tolerates a short outage)."""
        return (
            self._last_cloud_ok is not None
            and self._clock() - self._last_cloud_ok <= 2 * CLOUD_ERROR_SECONDS
        )

    def _cloud_due(self) -> bool:
        now = self._clock()
        if now < self._next_cloud:
            return False
        if self._last_cloud_ok is None or not self._units:
            return True
        if any(u.source != SOURCE_LOCAL for u in self._units.values()):
            interval = CLOUD_ACTIVE_SECONDS
        elif all(u.has_local_readings for u in self._units.values()):
            interval = CLOUD_IDLE_SECONDS
        else:
            interval = CLOUD_READINGS_SECONDS
        return now - self._last_cloud_ok >= interval

    async def _poll_cloud(self) -> list[Unit]:
        """Read the cloud; return units worth trying locally right away."""
        airconds = await super().get_airconds()
        self._last_cloud_ok = self._clock()
        try_now: list[Unit] = []
        for aircond in airconds:
            uid = aircond.unique_id
            state = self.cloud_states[aircond.ThingName]
            # Units missing from gethomepage would otherwise lose their name.
            metadata = {
                "ThingName": aircond.ThingName,
                **self._metadata_by_thing_name.get(aircond.ThingName, {}),
            }
            unit = self._units.get(uid)
            if unit is None:
                unit = self._units[uid] = Unit(metadata=metadata)
                try_now.append(unit)
            unit.metadata = metadata
            unit.cloud_state = state
            key = state.get("key") or ""
            if key and key != unit.key:
                if unit.key and unit not in try_now:  # e.g. re-paired in the app
                    try_now.append(unit)
                unit.key = key
                unit.next_local_try = 0.0
            if unit.source != SOURCE_LOCAL:
                unit.source = SOURCE_CLOUD
        if airconds:
            seen = {a.unique_id for a in airconds}
            for uid in [uid for uid in self._units if uid not in seen]:
                del self._units[uid]
        return try_now

    async def _poll_local(self, units: list[Unit]) -> None:
        await asyncio.gather(*(self._poll_unit(unit) for unit in units))

    async def _poll_unit(self, unit: Unit) -> None:
        if not unit.key or self._clock() < unit.next_local_try:
            return
        async with unit.lock:
            try:
                await self._read_unit(unit)
            except local.LocalError as err:
                unit.failures += 1
                was_local = unit.source == SOURCE_LOCAL
                if was_local and unit.failures < MAX_LOCAL_FAILURES:
                    _LOGGER.debug("%s missed a local Poll: %s", unit.name, err)
                    return
                if was_local:
                    _LOGGER.warning(
                        "%s stopped answering on the local network (%s); "
                        "using the cloud",
                        unit.name,
                        err,
                    )
                    unit.source = None  # until the cloud answers for it
                    self._next_cloud = 0.0
                else:
                    _LOGGER.debug("%s not reachable locally: %s", unit.name, err)
                unit.next_local_try = self._clock() + LOCAL_RETRY_SECONDS
            else:
                if unit.source != SOURCE_LOCAL:
                    _LOGGER.info("%s is reached over the local network", unit.name)
                unit.source = SOURCE_LOCAL
                unit.failures = 0

    async def _read_unit(self, unit: Unit) -> None:
        """Read a unit's state, finding its address first if necessary."""
        hosts = self._candidate_hosts(unit)
        if unit.source == SOURCE_LOCAL and unit.host:
            hosts = [unit.host]
        error = local.LocalError("its IP address is not known")
        for host in hosts:
            try:
                reply = await self._complete_status(unit, host)
            except local.LocalError as err:
                error = err
                continue
            unit.host = host
            unit.has_local_readings |= reply.has_readings
            unit.local_state.update(reply.state)
            return
        raise error

    async def _complete_status(self, unit: Unit, host: str) -> local.LocalReply:
        """Read the status; without any earlier state, insist on a complete one.

        Entities are created from the capability flags, so starting from a
        reply with a missing frame would leave some of them out.
        """
        for _ in range(3):
            reply = await local.get_status(host, unit.thing_name, unit.key, self._port)
            if unit.cloud_state or unit.has_local_readings:
                return reply
            if reply.has_readings and not reply.bad_frames:
                return reply
        raise local.LocalError("the status reply is incomplete")

    def _candidate_hosts(self, unit: Unit) -> list[str]:
        """Addresses to try: last known, configured, then the cloud's."""
        hosts = [unit.host] if unit.host else []
        hosts += self._hosts
        try:
            address = ipaddress.ip_address(str(unit.metadata.get("IP", "")).strip())
        except ValueError:
            pass
        else:
            if address.is_private:
                hosts.append(str(address))
        return list(dict.fromkeys(hosts))

    # --- Command ---------------------------------------------------------------

    async def _set_desired_state(self, unique_id: UniqueID, **state: Any) -> None:
        unit = self._units[unique_id]
        if unit.source == SOURCE_LOCAL and unit.host:
            try:
                async with unit.lock:
                    await local.set_status(
                        unit.host, unit.thing_name, unit.key, state, self._port
                    )
            except local.LocalError as err:
                _LOGGER.warning(
                    "Local command to %s failed (%s); using the cloud", unit.name, err
                )
            else:
                _LOGGER.debug("Set locally: %s %s", unit.name, state)
                self._remember(unique_id, unit, state)
                return
        await super()._set_desired_state(unique_id, **state)
        self._remember(unique_id, unit, state)

    def _remember(self, unique_id: UniqueID, unit: Unit, state: dict[str, Any]) -> None:
        """Apply a Command to our copy, so a next one doesn't build on old settings."""
        for copy in (unit.local_state, unit.cloud_state):
            if copy:
                copy.update(state)
        shadow = self.airconds_by_unique_id[unique_id].shadowState
        for name, value in state.items():
            setattr(shadow, name, value)
