# GO DAIKIN (Nathanael)

A Home Assistant integration that reads and controls Daikin air conditioners
through the GO DAIKIN cloud. The units have no local interface; the cloud is
the only path.

## Data freshness

**Shadow**:
The cloud's copy of one unit's settings and readings, which the integration reads and writes.
_Avoid_: device state, local state

**Shadow report**:
The unit sending its current readings up to the Shadow, on a roughly 10-minute heartbeat. A Command does not trigger one.
_Avoid_: update, push, sync

**Poll**:
The integration reading the Shadow from the cloud. A Poll never makes readings fresher than the last Shadow report.
_Avoid_: pull, refresh, update

**Command**:
A change of one or more settings sent to a unit through the cloud.
_Avoid_: publish, write

## Readings

**Power**:
The outdoor unit's electrical draw in watts, as the unit reports it.
_Avoid_: consumption, energy

**Energy**:
Power accumulated over time by the integration (kWh); the unit does not report it.
_Avoid_: power, usage

## Energy meter

**Running Time**:
How long a unit was switched on, whether or not its compressor was running.
_Avoid_: uptime, on-time, compressor time

**Rate**:
The price of one kWh, set by the user (default the PLN tariff).
_Avoid_: tariff, price

**Energy Cost**:
Energy priced at the Rate in force when that Energy was used.
_Avoid_: bill, cost

**Period**:
A local calendar day, week (starting Monday), month or year over which Energy, Running Time and Energy Cost are totalled.
_Avoid_: interval, cycle
