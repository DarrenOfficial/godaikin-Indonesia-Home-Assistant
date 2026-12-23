# GO DAIKIN Indonesia - Home Assistant Integration

A native Home Assistant integration for GO DAIKIN air conditioners, forked and maintained for **Indonesia** users. It controls your air conditioners **over your local network**, with the GO DAIKIN cloud as an automatic backup.
It brings Daikin Nusantara ACs, and other Daikin ACs that use the GO DAIKIN Indonesia app, into Home Assistant.

NOTE: This is an unofficial integration and is not affiliated with Daikin. It authenticates through the Philippine GO DAIKIN backend (a different login/API than other regions), which also works for Indonesia-region accounts since both regions share the same underlying user database.

Tested with **Daikin Nusantara Alpha Inverter (FTKH series)** units in Indonesia.

## Features
- Local control with automatic cloud backup
- Auto-discover air conditioners in GO DAIKIN
- Cool/Dry/Fan modes
- Temperature sensor and setting
- Fan speeds
- Eco/Breeze/Powerful/Sleep preset modes
- Vertical and Horizontal fan swings
- Power sensor and a built-in energy meter: kWh, running time and electricity
  cost per day / week / month / year (default PLN rate Rp 1630.31/kWh, configurable)
- Comprehensive diagnostics:
  - Compressor frequency, current, and running status
  - Indoor/Outdoor coil and discharge temperatures
  - Indoor/Outdoor fan RPM
  - Error code monitoring
  - Humidity sensor (when available)
- Status LED control
- Streamer (air purification) control
- Silent, Mold Suppression, Auto Coil Clean, iCool X, Outdoor Quiet, Comfort Airflow and
  Intelligent Eye switches (only on units that support them)
- Simulated mold-proof

## Installation

### HACS (Recommended)
1. [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=DarrenOfficial&repository=godaikin-Indonesia-Home-Assistant)
2. Or, add this as a custom repository in HACS:
   - Open HACS → **Integrations** → **⋮ (menu)** → **Custom repositories**
   - Paste: `https://github.com/DarrenOfficial/godaikin-Indonesia-Home-Assistant`
   - Category: **Integration**
   - Click **Create** → Search for "GO DAIKIN (Nathanael)" and install

### Manual Installation
1. Copy the `custom_components/godaikin_nathanael` directory to your Home Assistant's `custom_components` directory
2. Restart Home Assistant

## Configuration
1. Go to Settings → Devices & Services
2. Click "+ Add Integration"
3. Search for "GO DAIKIN (Nathanael)"
4. Enter your GO DAIKIN username (email) and password
5. Click Submit

Your air conditioners will be automatically discovered and added as devices.

## Local control

After setup, the integration talks to each AC directly on your network (TCP port 7002)
and checks it every 5 seconds. Nothing needs configuring if Home Assistant can reach
the AC's IP address.

| | Local | Cloud backup |
|---|---|---|
| Used when | The AC answers on your network | It doesn't answer 3 times in a row, or a local command fails |
| Settings and compressor on/off | Within seconds | Settings within seconds |
| Temperatures, humidity, power, fan RPM | Every 10 minutes | Every 10 minutes |
| Works without internet | Yes, see below | No |

- **The 10-minute limit is in the AC**, which only refreshes its readings that often.
  Polling faster doesn't help, locally or through the cloud. For live power or
  temperature, use a separate power meter or room sensor.
- **The cloud is still used** for the first setup, and about every 10 minutes to pick up
  new units and changed keys.
- **Without internet**, control and readings keep working, and Home Assistant can also
  restart, once it has reached the AC locally. This was tested with the integration's
  cloud access blocked, not with the AC itself cut off from the internet.
- **Connection** (diagnostic sensor) shows whether each AC is on `local` or `cloud`.
- **Give each AC a fixed IP address** (DHCP reservation) in your router. If the
  address the cloud reports is wrong, enter it under **Configure**.
- Each AC's encryption key is stored in Home Assistant's `.storage` folder. Anyone with
  that key and access to your network can control the AC. It is removed from
  diagnostics downloads.

Tested on an FTKH25YV with WiFi firmware V1.2.5d.

## Entities

For each air conditioner, the following entities will be created:

### Climate Entity
- **Control**: HVAC mode (Off, Cool, Dry, Fan Only)
- **Temperature**: Set and view current/target temperatures
- **Fan Mode**: Auto, Low, Medium, High
- **Swing Mode**: Off, Auto, Step 1-5 (vertical and horizontal)
- **Preset Modes**: None, Boost, Comfort, Eco, Sleep (availability depends on unit capabilities)

### Sensors
- **Power**: Current power consumption (W)
- **Indoor Temperature**: Indoor room temperature (°C)
- **Outdoor Temperature**: Outdoor air temperature (°C)
- **Indoor Humidity**: Indoor relative humidity (%) — available on units with humidity sensing
- **Mold-proof remaining**: Remaining time in mold-proof mode

### Energy Meter
The GO DAIKIN app doesn't show energy history, so the integration keeps its own meter.
It multiplies the Power the unit reports by the time between updates, counts how long
the unit is switched on, and prices the energy at your electricity rate. The meter is
saved, so it **survives Home Assistant restarts**.

| Sensor | All time | Today | This Week | This Month | This Year |
|---|---|---|---|---|---|
| Energy (kWh) | `Energy` | `Energy Today` | `Energy This Week` | `Energy This Month` | `Energy This Year` |
| Running Time (h) | `Running Time` | `Running Time Today` | `Running Time This Week` | `Running Time This Month` | `Running Time This Year` |
| Energy Cost (IDR) | `Energy Cost` | `Energy Cost Today` | `Energy Cost This Week` | `Energy Cost This Month` | `Energy Cost This Year` |

- Periods follow Home Assistant's time zone; weeks start on Monday.
- Each period sensor restarts from 0 when a new period begins. The finished period's
  value stays available in the `previous_value` attribute (with `previous_period`,
  e.g. `2026-11` for last month).
- **Electricity Rate** (diagnostic) shows the configured price, so you can also use it
  as the price entity in Home Assistant's Energy dashboard. Add the `Energy` sensor
  there as an individual device to get HA's own charts.
- Change the rate and currency in **Settings → Devices & Services → GO DAIKIN
  (Nathanael) → Configure**. Default: **1630.31 IDR per kWh** (PLN). A new rate applies
  from then on; cost already counted keeps the old rate.

Accuracy notes:
- The unit only reports fresh readings about every 10 minutes, so energy is an
  estimate built from those readings, not a utility-grade meter.
- Power is the outdoor unit's reported consumption, counted only while the unit is on
  and its compressor is running (the unit keeps reporting the last Power value after it
  switches off).
- Time when Home Assistant was off, or the unit couldn't be reached, for more than
  15 minutes is not counted.

### Diagnostic Sensors
Advanced telemetry, enabled by default:
- **Connection**: how the unit is reached right now, `local` or `cloud`
- **Compressor Running**: Binary indicator of compressor operation
- **Compressor Frequency**: Operating frequency (Hz)
- **Current**: Outdoor unit current draw (A)
- **Indoor Fan RPM**: Indoor fan speed
- **Outdoor Fan RPM**: Outdoor fan speed
- **Error Code**: Unit error code (0 = normal), grouped under the device's "Diagnostic" section
- **Indoor Coil Temperature**: Indoor heat exchanger temperature (°C), grouped under "Diagnostic"
- **Outdoor Coil Temperature**: Outdoor heat exchanger temperature (°C), grouped under "Diagnostic"
- **Discharge Temperature**: Compressor discharge temperature (°C), grouped under "Diagnostic"

### Configuration
- **Mold-proof**: After the aircond is turned off, run it on fan mode for an hour to reduce mold and bacteria buildup. This is simulated and does not use Daikin's built-in mold-proof mode.
- **Status LED**: Control the air conditioner's status LED light (if supported)
- **Silent**, **Mold Suppression**, **Auto Coil Clean**, **iCool X**: on/off switches for
  the unit's own features, created only when the unit reports supporting them. These
  map to raw fields whose exact behaviour Daikin doesn't document; check the AC and
  the GO DAIKIN app after trying one.
- **Outdoor Quiet**, **Comfort Airflow**, **Intelligent Eye**: also created only on units
  that report them. Comfort Airflow makes the AC turn its swing off, and the swing stays
  off afterwards. Intelligent Eye can be switched on, but no motion data has been seen
  from the AC, so there is no motion sensor. These names are our best reading of the raw
  fields.
- **Coil Cleaning**: shows when a coil cleaning cycle is running
- **Options** (Configure button): AC IP addresses, mold-proof duration, electricity rate, currency

## Troubleshooting

### Authentication Failed
- Verify your GO DAIKIN username (email) and password are correct
- Ensure your GO DAIKIN account is active and has active subscriptions

### No Air Conditioners Found
- Check that your air conditioners are properly registered in the GO DAIKIN app
- Ensure your GO DAIKIN subscription is active

### Entities Not Updating
- Readings (temperatures, power, current…) only change about every 10 minutes. The
  unit itself refreshes them on that schedule, and polling faster can't make them
  fresher. Settings you change (mode, temperature, fan) show up right away.
- Check the integration logs in Settings → System → Logs
- Check the **Connection** sensor. On `cloud`, verify your internet connection

### Can it work locally / without the cloud?
Yes, after the first setup. See [Local control](#local-control). Setup itself needs
internet, because the encryption keys come from your GO DAIKIN account.

### The Connection sensor stays on `cloud`
- Home Assistant must be able to reach the AC on **TCP port 7002**. If they are on
  different networks (VLANs), allow that in your router.
- The cloud may report a wrong or outdated IP address. Look up the AC's address in your
  router and enter it in **Settings → Devices & Services → GO DAIKIN (Nathanael) →
  Configure**.
- Older WiFi firmware may not support this. It was tested on V1.2.5d.

The integration looks for the AC locally again every minute.

### Turning off the beep
Not possible from Home Assistant: the unit has no setting for the beep, locally or in the cloud.

## Development

- `local.py`: the local protocol (TCP 7002, AES-encrypted JSON). Based on
  [smurmann/godaikin](https://github.com/smurmann/godaikin)'s protocol notes, plus one
  finding of our own: the AC answers a status request with about 12 messages, and the
  readings are in the later ones.
- `local_first.py`: chooses between local and cloud for each AC.
- `api.py` and `auth.py`: the GO DAIKIN cloud API. Login goes through the "universal
  login" service, and device data through the regional API gateway.

## Support

For issues and feature requests, please use the [GitHub issue tracker](https://github.com/DarrenOfficial/godaikin-Indonesia-Home-Assistant/issues).

This is a fork of [ianpogi5/godaikin-ph-ha](https://github.com/ianpogi5/godaikin-ph-ha) (Philippine region), itself a fork of the original [doubleukay/godaikin-ha](https://github.com/doubleukay/godaikin-ha).

## License

Copyright 2025 Woon Wai Keen

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
