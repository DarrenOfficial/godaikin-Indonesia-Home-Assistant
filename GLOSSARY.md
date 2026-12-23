# GO DAIKIN (Nathanael)

A Home Assistant integration that reads and controls Daikin air conditioners
over the local network, with the GO DAIKIN cloud as backup.

## Connection

**Local**:
Reaching a unit directly over the home network. Preferred whenever the unit answers.
_Avoid_: LAN mode, offline mode

**Cloud**:
Reaching a unit through the GO DAIKIN service. Used when a unit doesn't answer locally, and to learn units and their Keys.
_Avoid_: remote, online mode

**Key**:
The per-unit secret that encrypts Local messages. It comes from the Cloud.
_Avoid_: password, token

## Data freshness

**Shadow**:
The cloud's copy of one unit's settings and readings, which the integration reads and writes.
_Avoid_: device state, local state

**Shadow report**:
The unit refreshing its readings, on a 10-minute heartbeat, for both the Shadow and Local replies. A Command does not trigger one.
_Avoid_: update, push, sync

**Poll**:
The integration reading a unit's settings and readings, Local or from the Shadow. A Poll never makes readings fresher than the last Shadow report.
_Avoid_: pull, refresh, update

**Command**:
A change of one or more settings sent to a unit, Local first and through the Cloud if that fails.
_Avoid_: publish, write

## Controls

**Preset**:
One app feature chosen from the climate card. Only one is active at a time.
_Avoid_: mode, scene

**Quick timer**:
A one-off countdown that turns a unit on or off, kept by Home Assistant and not by the unit or the Cloud.
_Avoid_: schedule, weekly timer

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
