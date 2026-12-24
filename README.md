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
- Fan speeds: Auto, Quiet and Level 1-5 (3 levels on some models)
- Powerful, Low Watt, Smart Humid, Smart Anti-Mould, Breeze, Eco and Sleep presets
- Separate controls for each feature, so you can combine them
- Vertical, horizontal and 3D airflow
- Quick timers: turn off or on in N minutes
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
- Coil Clean, Auto Coil Clean, Smart Care and Intelligent Eye settings
- Only the features your unit reports are shown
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
- **Fan Mode**: Auto, Quiet, Level 1-5. Units with 3 levels show Low, Medium, High.
- **Swing** (up/down): Off, Auto, or a fixed position: Top, Upper middle, Lower middle,
  Bottom
- **Horizontal swing**: Off, Auto, or a fixed position: Left, Centre left, Centre, Centre
  right, Right (as seen when facing the AC)
- **Preset Modes** (only those the unit supports):

| Preset | In automations | Works in |
|---|---|---|
| Powerful | `boost` | any mode |
| Low Watt Lv1 / Lv2 | `low_watt_1`, `low_watt_2` | Cool, Dry |
| Smart Humid: Low / Medium / High activity | `smart_humid_low`, `smart_humid_medium`, `smart_humid_high` | Cool |
| Smart Anti-Mould | `smart_anti_mould` | Cool |
| Breeze, Eco, Sleep | `comfort`, `eco`, `sleep` | any mode |

Things to know about presets:
- **One preset at a time.** Everything under Other controls can stay on alongside a
  preset, except where the GO DAIKIN app doesn't allow it (see the table there).
- **Smart Humid sets the temperature** to the app's default: 26 °C (Low), 24 °C (Medium)
  or 23 °C (High). You can change it afterwards.
- **The AC changes other settings itself.** Smart Humid and Smart Anti-Mould set the fan to
  Auto or Quiet. The AC doesn't restore it.
- The fan levels are `low`, `medium_low`, `medium`, `medium_high` and `high` in automations.

### Other controls
Each feature has its own control on the device page, so you can use several at once, such
as Low Watt with Outdoor Quiet, Comfort Airflow and Streamer. As in the GO DAIKIN app,
some features switch others off:

| Switching on | Switches off |
|---|---|
| Low Watt | Powerful, Smart Humid, Quiet |
| Powerful | Low Watt, Outdoor Quiet, Quiet, Eco |
| Quiet (Silent) | Low Watt, Powerful, Outdoor Quiet, Eco |
| Outdoor Quiet | Powerful, Smart Humid |
| Smart Humid | Low Watt, Smart Anti-Mould |
| Smart Anti-Mould | Smart Humid, Outdoor Quiet |
| Comfort Airflow | Swing, Intelligent Eye Airflow |

- **Turn Off In**, **Turn On In**: minutes until the AC turns off or on (0 cancels). The
  timer runs in Home Assistant, survives a restart and doesn't show in the GO DAIKIN app.
  For weekly timers, use a Home Assistant schedule or automation.
- **Low Watt**: Off, Lv1, Lv2
- **Intelligent Eye Energy Saving** and **Intelligent Eye Airflow** (Off, Direct, Indirect).
  There is no motion sensor, because no motion data has been seen from the AC.
- **3D Airflow**: vertical and horizontal swing together
- **Coil Clean**: a cleaning cycle of about 2 hours. Changing any setting ends it.
- **Powerful**, **Streamer**, **Silent** (the Quiet fan mode), **Smart Humid** (Low
  activity), **Smart Anti-Mould** (was Mold Suppression), **Outdoor Quiet**, **Smart Care**
- **Comfort Airflow**: stops the swing, which stays off afterwards
- **Auto Coil Clean**: the AC's own drying cycle after it is turned off. The GO DAIKIN app
  calls this Mold Proof; don't confuse it with the simulated Mold-proof below.

### All controls on one card
Home Assistant's climate pop-up only has buttons for mode, preset, fan and swing, and an
integration can't add more. This card puts the rest next to them. Add a **Manual** card to
a dashboard, paste this, and replace the entity names with yours:

```yaml
type: vertical-stack
cards:
  - type: thermostat
    entity: climate.bedroom
    features:
      - type: climate-hvac-modes
      - type: climate-preset-modes
        style: dropdown
      - type: climate-fan-modes
        style: dropdown
      - type: climate-swing-modes
        style: dropdown
      - type: climate-swing-horizontal-modes
        style: dropdown
  - type: entities
    entities:
      - number.bedroom_turn_off_in
      - number.bedroom_turn_on_in
      - select.bedroom_low_watt
      - switch.bedroom_3d_airflow
      - switch.bedroom_streamer
      - switch.bedroom_intelligent_eye_energy_saving
      - select.bedroom_intelligent_eye_airflow
      - switch.bedroom_coil_clean
      - switch.bedroom_auto_coil_clean
      - switch.bedroom_smart_care
```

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
- **Intelligent Eye Notification**: the reminder the GO DAIKIN app sends to your phone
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
