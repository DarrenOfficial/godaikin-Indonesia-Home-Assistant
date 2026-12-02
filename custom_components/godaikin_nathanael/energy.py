"""
Energy meter for GO DAIKIN air conditioners.

Integrates the unit's reported Power (Sta_ODPwrCon, watts) over time into
Energy (kWh), counts how long the unit is switched on, and prices the Energy
at the configured rate. Totals are kept for all time and for the current
day / week / month / year in local time, with the previous period's values
kept for comparison.

The unit only sends a Shadow report about every 10 minutes, so Power is a
step function: each Poll multiplies the last reported Power by the time
since the previous Poll. Gaps longer than MAX_GAP (Home Assistant was down,
or the cloud was unreachable) are not counted rather than guessed.

This module has no Home Assistant imports so the maths can be tested on its
own; the coordinator handles storage and the clock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

MAX_GAP = timedelta(minutes=15)

PERIODS = ("day", "week", "month", "year")


def period_key(period: str, local_now: datetime) -> str:
    """Return the identifier of the period that local_now falls in."""
    if period == "day":
        return local_now.strftime("%Y-%m-%d")
    if period == "week":
        iso_year, iso_week, _ = local_now.isocalendar()  # weeks start Monday
        return f"{iso_year}-W{iso_week:02d}"
    if period == "month":
        return local_now.strftime("%Y-%m")
    if period == "year":
        return local_now.strftime("%Y")
    raise ValueError(period)


def period_start(period: str, key: str) -> date:
    """Return the first local day of the period identified by key."""
    if period == "day":
        return date.fromisoformat(key)
    if period == "week":
        iso_year, iso_week = key.split("-W")
        return date.fromisocalendar(int(iso_year), int(iso_week), 1)
    if period == "month":
        return date.fromisoformat(f"{key}-01")
    if period == "year":
        return date(int(key), 1, 1)
    raise ValueError(period)


@dataclass
class Totals:
    """Energy, on-time and cost accumulated over some span of time."""

    kwh: float = 0.0
    on_seconds: float = 0.0
    cost: float = 0.0

    def add(self, kwh: float, on_seconds: float, cost: float) -> None:
        self.kwh += kwh
        self.on_seconds += on_seconds
        self.cost += cost

    def to_dict(self) -> dict[str, float]:
        return {"kwh": self.kwh, "on_seconds": self.on_seconds, "cost": self.cost}

    @staticmethod
    def from_dict(data: dict[str, Any] | None) -> "Totals":
        data = data or {}
        return Totals(
            kwh=float(data.get("kwh", 0.0)),
            on_seconds=float(data.get("on_seconds", 0.0)),
            cost=float(data.get("cost", 0.0)),
        )


@dataclass
class PeriodTotals:
    """Totals for the current period plus the one before it."""

    key: str = ""
    current: Totals = field(default_factory=Totals)
    previous_key: str | None = None
    previous: Totals | None = None

    def roll_to(self, key: str) -> None:
        """Start a new period if key differs from the current one."""
        if key == self.key:
            return
        if self.key:
            self.previous_key, self.previous = self.key, self.current
        self.key, self.current = key, Totals()

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "current": self.current.to_dict(),
            "previous_key": self.previous_key,
            "previous": self.previous.to_dict() if self.previous else None,
        }

    @staticmethod
    def from_dict(data: dict[str, Any] | None) -> "PeriodTotals":
        data = data or {}
        return PeriodTotals(
            key=data.get("key", ""),
            current=Totals.from_dict(data.get("current")),
            previous_key=data.get("previous_key"),
            previous=Totals.from_dict(data["previous"]) if data.get("previous") else None,
        )


@dataclass
class UnitMeter:
    """Meter state for one air conditioner."""

    total: Totals = field(default_factory=Totals)
    periods: dict[str, PeriodTotals] = field(
        default_factory=lambda: {p: PeriodTotals() for p in PERIODS}
    )
    last_sample: datetime | None = None  # UTC; not persisted

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total.to_dict(),
            "periods": {p: self.periods[p].to_dict() for p in PERIODS},
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "UnitMeter":
        periods = data.get("periods", {})
        return UnitMeter(
            total=Totals.from_dict(data.get("total")),
            periods={p: PeriodTotals.from_dict(periods.get(p)) for p in PERIODS},
        )


class EnergyMeter:
    """Energy, on-time and cost meters for every air conditioner."""

    def __init__(self, rate: float):
        self.rate = rate  # currency per kWh, applied to Energy as it accrues
        self.units: dict[str, UnitMeter] = {}

    def sample(
        self,
        unique_id: str,
        power_w: float,
        is_on: bool,
        utc_now: datetime,
        local_now: datetime,
    ) -> None:
        """Account for the time since this unit's previous sample."""
        meter = self.units.setdefault(unique_id, UnitMeter())
        for period in PERIODS:
            meter.periods[period].roll_to(period_key(period, local_now))

        last, meter.last_sample = meter.last_sample, utc_now
        if last is None:
            return
        elapsed = utc_now - last
        if elapsed <= timedelta(0) or elapsed > MAX_GAP:
            return

        seconds = elapsed.total_seconds()
        kwh = max(power_w, 0) / 1000 * seconds / 3600
        on_seconds = seconds if is_on else 0.0
        cost = kwh * self.rate

        meter.total.add(kwh, on_seconds, cost)
        for period in PERIODS:
            meter.periods[period].current.add(kwh, on_seconds, cost)

    def total(self, unique_id: str) -> Totals:
        meter = self.units.get(unique_id)
        return meter.total if meter else Totals()

    def period(self, unique_id: str, period: str) -> PeriodTotals:
        meter = self.units.get(unique_id)
        return meter.periods[period] if meter else PeriodTotals()

    def to_dict(self) -> dict[str, Any]:
        return {uid: m.to_dict() for uid, m in self.units.items()}

    def load(self, data: dict[str, Any] | None) -> None:
        self.units = {uid: UnitMeter.from_dict(d) for uid, d in (data or {}).items()}
