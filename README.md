# Sage Coffee Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Tests](https://github.com/b0dea/sageha/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/b0dea/sageha/actions/workflows/tests.yml)
[![Validate](https://github.com/b0dea/sageha/actions/workflows/validate.yaml/badge.svg?branch=main)](https://github.com/b0dea/sageha/actions/workflows/validate.yaml)

Home Assistant custom integration for Sage/Breville connected coffee machines.

> Maintained by [b0dea](https://github.com/b0dea), built on [simonjgreen/sageha](https://github.com/simonjgreen/sageha) and on work by other contributors: see [Credits](#credits).
> [CREDITS.md](CREDITS.md) lists what this project adds and where each part came from.

## Features

- **Power Control**: Turn your coffee machine on (wake) and off (sleep)
- **Real-time State Monitoring**: See if your machine is ready, warming up, or asleep
- **Temperature Sensors**: Monitor brew and steam boiler temperatures
- **Configuration Sensors**: View theme, brightness, grind size, and more
- **Low-water Fault Sensor**: Detect reported low-water and empty-tank warnings
- **Wake Schedule**: See when your machine is next scheduled to switch on automatically
- **Firmware Version**: Check the installed firmware version from the device page
- **Live Activity**: Follow the warm-up on your phone's Lock Screen through the companion app
- **Notifications**: Get told on your phone when the machine is ready, the water tank needs refilling, or it reports a fault, with no automation to write
- **Warm-up**: See how far along the machine is and when it will be ready, and how long the last warm-up took
- **Settings**: Change the auto-off time, the screen's temperature unit, brightness, volume and theme
- **Blueprints**: Have the machine ready by a set time or for your phone alarm, and off when nobody is home
- **Warnings that explain themselves**: A repair message when the machine's region blocks remote power-on or its clock is in another time zone

## Supported Machines

This integration uses the [sagecoffee](https://github.com/b0dea/sagecoffee) library and supports WiFi-connected Sage/Breville machines:

- Sage/Breville Oracle Dual Boiler (BES995): state, temperatures, settings and remote power
- Sage/Breville Oracle Jet (BES985): sensors only. The Jet's Wi-Fi is for firmware updates and it ignores commands, so no power switch or settings are created for it

## Before you start: link the machine to an account

The integration only sees a machine that is linked ("paired") to a Sage/Breville account.

| Your situation | What to do |
| --- | --- |
| The Sage+ Coffee or Breville+ Coffee app is in your app store | Link the machine with the app: it scans the QR code under **Settings → Connectivity → Connect to app** on the machine. Then install this integration. |
| The app is not in your app store | Follow the [step-by-step guide](https://github.com/b0dea/sagecoffee/blob/main/docs/pairing.md#step-by-step): create an account on the brand's website, set the machine's region to a country where the app is offered, and link it from a computer with Bluetooth using `sagectl pair`. Then install this integration. |
| The machine is linked, but "on" does nothing, or its clock is wrong | The region on the machine. See [Repairs](#repairs) and the guide's [troubleshooting table](https://github.com/b0dea/sagecoffee/blob/main/docs/pairing.md#if-something-goes-wrong). |

The region matters even after linking: it decides whether the machine obeys a remote power-on, and it sets the machine's clock. Choose a country where the app is offered and that shares your time zone, and leave it there.

## Installation

### HACS (Recommended)

HACS's default list has the original integration this one is built on. To install this one:

1. Open HACS in Home Assistant
2. Three dots menu → **Custom repositories** → add `https://github.com/b0dea/sageha` with type **Integration**
3. Search for "Sage Coffee", click on it and select "Download"
4. Restart Home Assistant

If the original's version is already installed, remove it in HACS first. The configured integration and its entities stay.

### Manual Installation

1. Download the `custom_components/sagecoffee` folder from this repository
2. Copy it to your Home Assistant `config/custom_components/` directory
3. Restart Home Assistant

## Configuration

1. Go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for "Sage Coffee"
4. Choose your authentication method:
   - **Email and Password**: Enter your Sage/Breville account credentials. If your account has two-step verification enabled, you will then be asked for the code from your authenticator app
   - **Refresh Token**: If you already have a refresh token from the sagectl CLI tool
   - **Machine Type**: Select Sage (Europe), Breville (Rest of the world) or Lelit

### Getting a Refresh Token (Advanced)

If you prefer not to enter your password in Home Assistant, you can use the sagectl CLI tool to obtain a refresh token:

```bash
pip install "sagecoffee @ git+https://github.com/b0dea/sagecoffee"
sagectl bootstrap --username your.email@example.com
```

Then paste the refresh token from `~/.config/sagecoffee/config.toml` into Home Assistant.

### Live Activity

The integration can show the machine warming up as a Live Activity on iOS (Lock Screen and Dynamic Island) or a Live Update on Android, through the Home Assistant companion app. To turn it on, go to **Settings → Devices & services → Sage Coffee → Configure** and set:

- **Show warm-up Live Activity**: on or off
- **Devices**: the companion app devices to show it on
- **Keep "Ready" visible for**: how many minutes the activity stays after the machine is ready (0 ends it immediately)
- **Update every**: the shortest time between temperature updates; 0 (the default) sends every change straight away
- **Show steam boiler temperature**: on dual boiler machines, show the steam boiler on a second line (off by default)

The activity starts when the machine begins warming up, shows the brew boiler's progress towards its target temperature, changes to "Ready to brew" when the machine is ready, and ends if the machine goes back to sleep. Tapping it opens the machine's device page in the companion app. Temperatures arrive by push from the machine, which sends a report about every 15 seconds while warming up, so a warm-up from cold takes around 15 updates. With **Update every** at 0 each report is shown straight away. Progress updates are sent at low priority, which iOS may delay or batch, and iOS may throttle activities that update very often.

To check that it works without waking the machine, press the **Test Live Activity** button on the machine's device page: it shows a simulated warm-up, then "Ready to brew", and ends after about 30 seconds.

This needs iOS 17.2 or later, or Android 16 or later, and a companion app version with Live Activity support. See the [companion app documentation](https://companion.home-assistant.io/docs/notifications/live-activities) for details. Away from home, the app needs a working remote connection for the activity to update.

### Notifications

The integration can send a notification when something happens on the machine. Go to **Settings → Devices & services → Sage Coffee → Configure** and set:

- **Send notifications to**: any of Home Assistant's notifiers. Companion app devices are the usual choice; services such as Telegram work too.
- **Notify when**: the events to send. Ready, water low and fault are preselected.

| Event | Sent when |
| --- | --- |
| The machine is ready to brew | It finishes heating after being switched on. The message says how long the warm-up took, for example "Ready to brew. Heated up in 4 min 30 s." |
| The machine is switched on | It leaves sleep, by any route: its own button, a wake schedule, Home Assistant |
| The machine is switched off | It goes to sleep, including its own auto-off |
| The water tank needs refilling | It reports a low-water or empty-tank fault |
| The machine reports a fault | Any other fault appears; the notification names it |

Each kind of event replaces its own earlier notification, and tapping one opens the machine's device page.

Things worth knowing:

- Nothing is sent for the state the machine is in when Home Assistant starts. Only changes seen after that count.
- The warm-up time is left out when it was not seen from start to end: Home Assistant started in the middle of it, the machine dropped off the cloud during it, or the machine was already hot.
- A machine that drops off the cloud and comes back in the same state sends nothing.
- "Ready" and the Live Activity overlap: with both on, a companion app device shows both.
- Events arrive through the vendor's cloud, usually within seconds.

The same events fire the **Machine event** entity, so an automation can react to them without the notification option. See [Automations](#automations).

## Entities

For each coffee machine, the integration creates:

### Switch

| Entity | Description                               |
| ------ | ----------------------------------------- |
| Power  | Turn the machine on (wake) or off (sleep) |

### Button

| Entity             | Description                                                              |
| ------------------ | ------------------------------------------------------------------------ |
| Test Live Activity | Plays a short simulated warm-up on the Live Activity devices (~30 s)     |

### Text

| Entity | Description                               |
| ------ | ----------------------------------------- |
| Name   | Set appliance name                        |

### Select

| Entity | Description                               |
| ------ | ----------------------------------------- |
| Theme  | Set theme (dark/light)                    |
| Auto-off after | How long the machine stays on untouched: 5, 10, 15 or 20 minutes. The machine offers no other values |
| Screen temperature unit | Celsius or Fahrenheit on the machine's own screen. Home Assistant's sensors stay in Celsius |

Settings can only be changed while the machine is on, so these are unavailable while it sleeps.

### Light

| Entity     | Description                                      |
| ---------- | ------------------------------------------------ |
| Work Light | Cup warmer illumination — on/off with brightness |

### Number

| Entity             | Description                       |
| ------------------ | --------------------------------- |
| Display Brightness | Set display brightness percentage |
| Volume             | Set volume level percentage       |

### Event

| Entity        | Description                                                                 |
| ------------- | --------------------------------------------------------------------------- |
| Machine event | Fires `ready`, `turned_on`, `turned_off`, `water_low` or `fault` as they happen. A `fault` event carries the fault's name or code in its `fault` attribute, and a `ready` event the length of the warm-up in `warm_up_seconds` when it was measured |

### Binary Sensors

| Entity    | Description                                         |
| --------- | --------------------------------------------------- |
| Low Water | Problem indicator for low-water or empty-tank faults |

Low Water turns on for error code `31102` (low water) or `29120` (empty tank),
and off when a valid reported error list contains neither code. Missing or
malformed error data makes the sensor unavailable unless a recognized water
fault is present. Updates depend on Sage/Breville cloud reports and can be
delayed. This is not a water-level percentage.

### Sensors

| Entity                   | Description                                    |
| ------------------------ | ---------------------------------------------- |
| State                    | Current machine state (ready, warming, asleep) |
| Brew Temperature         | Current brew boiler temperature                |
| Brew Target Temperature  | Target brew boiler temperature                 |
| Steam Temperature        | Current steam boiler temperature (dual boiler) |
| Steam Target Temperature | Target steam boiler temperature (dual boiler)  |
| Theme                    | Display theme (dark/light)                     |
| Display Brightness       | Display brightness percentage                  |
| Grind Size               | Current grinder setting                        |
| Volume                   | Volume level percentage                        |
| Auto-off Time            | Idle time before auto-sleep (minutes)          |
| Next Wake Time           | Next scheduled automatic wake time             |
| Wake Schedule            | Enabled wake times, e.g. `Weekdays 06:30 · Weekends 08:00`; every schedule (also disabled ones) is listed in the `schedules` attribute |
| Temperature Unit         | Configured temperature unit                    |
| Timezone                 | Configured machine timezone                    |
| Remote Wake              | Whether remote wake is enabled                 |
| Last Paired              | Last cloud pairing timestamp                   |
| State Report Version     | Latest WebSocket state report version          |
| Firmware Version         | Installed firmware version (diagnostic)        |
| MCU Firmware Version     | Installed MCU firmware version (diagnostic)    |
| OTA Service Version      | Installed OTA service version (diagnostic)     |
| SOM Image Version        | Installed SOM image version (diagnostic)       |
| Errors Count             | Number of appliance errors; names in `errors`  |
| Wi-Fi Signal Strength    | Reported Wi-Fi signal strength (diagnostic)    |
| Warm-up progress         | Percent of the way from where the brew boiler started to its target. 0 asleep, 100 ready |
| Ready at                 | When the machine is expected to be ready, while it warms up. An estimate from the heating rate so far |
| Last warm-up             | How long the last complete warm-up took. The blueprints use it as their lead time |
| Firmware update          | The cloud's update request for the machine: none, waiting for approval on the machine, updating, cancelled, failed (diagnostic) |

## Actions

### Enable wake schedule
```yaml
action: sagecoffee.set_wake_schedule
data:
  serial: YOUR_SERIAL_NUMBER
  hours: 7
  minutes: 30
  days:
    - mon
    - tue
    - wed
    - thu
    - fri
```

The `days` field is optional. If omitted, the schedule runs every day. The `enabled` field (default `true`) can be set to `false` to create a disabled schedule.

Existing schedules, including ones created in the Sage/Breville app, are kept: the new schedule is added alongside them, and calling the action again with the same time and days enables or disables that schedule.

### Disable wake schedule

```yaml
action: sagecoffee.disable_wake_schedule
data:
  serial: YOUR_SERIAL_NUMBER
```

### Remove wake schedule

Deletes a schedule instead of only switching it off. Give the time, and the days if it does not run every day:

```yaml
action: sagecoffee.remove_wake_schedule
data:
  hours: 6
  minutes: 30
  days: [mon, tue, wed, thu, fri]
```

With no time it deletes every schedule. `serial` is only needed with more than one machine. A schedule made in the vendor app is matched by its time and days, however the app wrote them.

## Repairs

Two settings on the machine break remote use without any error. The integration shows a repair message (**Settings → System → Repairs**) while either applies, and removes it when the machine reports otherwise.

- **The machine cannot be switched on remotely.** The machine reports remote power-on as off. On an Oracle Dual Boiler that follows the region chosen on its screen: in a region where the vendor app is not offered it stays linked and can be switched off, but ignores "on". The Power switch refuses to turn on and says why, because a request sent anyway would wait in the cloud and switch the machine on later.
- **The machine is set to another time zone.** Wake schedules run on the machine's clock. In a region with the vendor app, the machine takes its time zone from the region and ignores one sent through the cloud.

## Blueprints

Ready-made automations. Import one from **Settings → Automations & scenes → Blueprints → Import blueprint** with its address:

| Blueprint | What it does | Address |
| --- | --- | --- |
| Ready by a set time | Switches the machine on one warm-up, plus a margin, before the time you choose, on the days you choose | `https://github.com/b0dea/sageha/blob/main/blueprints/automation/sagecoffee/ready_by_time.yaml` |
| Ready when my phone alarm rings | The same, timed to the companion app's Next alarm sensor (Android) | `https://github.com/b0dea/sageha/blob/main/blueprints/automation/sagecoffee/ready_for_phone_alarm.yaml` |
| Off when nobody is home | Switches the machine off once everybody has been away for a few minutes | `https://github.com/b0dea/sageha/blob/main/blueprints/automation/sagecoffee/off_when_nobody_home.yaml` |

The first two read the **Last warm-up** sensor, so their lead time follows your machine and the season. Until a warm-up has been measured they use a fallback you set.

The machine's own wake schedules do the same job as "ready by a set time" without Home Assistant running. The blueprint is for when it should depend on something Home Assistant knows, such as whether anyone is home.

## Voice assistants

The Power switch works with any voice assistant Home Assistant is connected to. Two ways that need no subscription:

- **Alexa, on the same network**: Home Assistant's built-in [Emulated Hue](https://www.home-assistant.io/integrations/emulated_hue) presents the switch to Echo devices as a light. Expose only this switch, set `listen_port: 80`, and run device discovery in the Alexa app. On and off only, and some Echo models do not discover it. **This is the route that was set up and tried with this integration**: Echo devices found the machine through plain discovery and switched it on and off within seconds.
- **Matter**: a Home Assistant Matter bridge add-on presents the switch to any Matter controller, Echo devices included. Not tried here.

Because Alexa sees the machine as a light with this workaround, keep it out of Alexa groups that hold real lights, or "turn off the lights" switches it off too. An Alexa routine can use it like any device, for example to switch it on when a morning alarm is dismissed.

Example configuration for Emulated Hue (the entity name is yours to adapt):

```yaml
emulated_hue:
  listen_port: 80
  expose_by_default: false
  entities:
    switch.oracle_dual_boiler_power:
      name: "Coffee machine"
      hidden: false
```

Remote power-on has to be allowed by the machine for "turn on" to work; see [Repairs](#repairs).

## Dashboard

A card built from Home Assistant's own card types; replace the entity names with yours:

```yaml
type: vertical-stack
cards:
  - type: tile
    entity: switch.oracle_dual_boiler_power
    name: Coffee machine
    state_content: [state, last-changed]
  - type: gauge
    entity: sensor.oracle_dual_boiler_warm_up_progress
    name: Warm-up
    min: 0
    max: 100
  - type: entities
    entities:
      - sensor.oracle_dual_boiler_state
      - sensor.oracle_dual_boiler_ready_at
      - sensor.oracle_dual_boiler_brew_temperature
      - sensor.oracle_dual_boiler_steam_temperature
      - binary_sensor.oracle_dual_boiler_low_water
      - sensor.oracle_dual_boiler_wake_schedule
      - select.oracle_dual_boiler_auto_off_after
```

## Automations

Here are some example automations you can create:

### Wake up machine before your morning alarm

```yaml
automation:
  - alias: "Morning Coffee Warmup"
    trigger:
      - platform: time
        at: "06:30:00"
    condition:
      - condition: time
        weekday:
          - mon
          - tue
          - wed
          - thu
          - fri
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.oracle_dual_boiler_power
```

### Do something when the machine is ready

For a plain phone notification, use the [Notifications](#notifications) option; no automation is needed. For anything else, trigger on the Machine event entity:

```yaml
automation:
  - alias: "Coffee machine ready"
    trigger:
      - platform: state
        entity_id: event.oracle_dual_boiler_machine_event
    condition:
      - condition: template
        value_template: "{{ trigger.to_state.attributes.event_type == 'ready' }}"
    action:
      - service: light.turn_on
        target:
          entity_id: light.kitchen_counter
```

Triggering on the State sensor changing to `ready` also works, but it fires again each time the machine reconnects to the cloud while ready.

## Things that will trip you up

- **Everything goes through the vendor's cloud.** The machine has no local connection. Without internet, or when the vendor's service is down, the entities go unavailable.
- **A command has no answer.** The cloud accepts a request whether or not the machine will act on it. The integration shows the new value and corrects it from the machine's next report.
- **The region on the machine matters.** It decides remote power-on and the machine's time zone. See [Repairs](#repairs).
- **Settings need the machine on.** They are unavailable while it sleeps.
- **The machine reports little.** State, two temperatures, grind size, settings and faults. No shot counter, water level or descale reminder exists to show.
- **Temperatures are always Celsius** in Home Assistant; change how they are shown in each sensor's settings.
- **The Oracle Jet is sensors only.** It ignores commands.

The library's [API notes](https://github.com/b0dea/sagecoffee/blob/main/docs/api.md) have the details behind each of these.

## Troubleshooting

### Authentication Issues

- Ensure your Sage/Breville account credentials are correct
- Try using the sagectl CLI tool to verify your credentials work
- Check that your machine is connected to WiFi and visible in the Sage/Breville app

### Device appears in app but not in integration

If you can see your machine in the official Sage/Breville mobile app but it's not appearing in Home Assistant:

- Check that you're using a **regular email and password account** for authentication
- Google account sign-in does not bind your identities between the app and the integration
- If you only have a Google account, consider creating a password-protected account through the Sage/Breville account settings and use that for Home Assistant

### Connection Issues

- The integration uses WebSocket for real-time updates; ensure your Home Assistant instance can reach `iot-api-ws.breville.com`
- If the connection to the Sage/Breville cloud is lost, the entities become unavailable and the integration keeps reconnecting by itself. If it is still down after 5 minutes, a "Sage Coffee lost its connection to the cloud" message appears under **Settings → Repairs**; it disappears once the connection is back
- Check Home Assistant logs for detailed error messages

### Diagnostics

On the device page, **Download diagnostics** gives a file with the last state the machine reported and the newest messages received from the cloud. Serial numbers, the appliance name and network names are removed. Attach it when reporting a problem.

### Machine Not Found

- Ensure your machine is paired with your Sage/Breville account
- Try re-pairing the machine using the official Sage/Breville app

## Removal

1. Go to **Settings** → **Devices & Services**
2. Find "Sage Coffee" and click on it
3. Click the three dots menu and select **Delete**
4. If installed via HACS, also remove it there: go to **HACS** → find "Sage Coffee" → click the three dots menu → **Remove**
5. Restart Home Assistant if prompted

## Contributing and Security

Contributions are welcome through pull requests; [CONTRIBUTING.md](CONTRIBUTING.md) says how, and what must never go into the repository. Reports from machines other than the Oracle Dual Boiler are especially useful. [SECURITY.md](SECURITY.md) says how to report a vulnerability privately.

## What it was tested with

- A Sage Oracle Dual Boiler (BES995), linked to a Sage account. Everything in this README was tried on it unless it says otherwise.
- Home Assistant 2026.11, with the iOS companion app for notifications.
- Alexa through Emulated Hue, as described under [Voice assistants](#voice-assistants).
- Linking a machine without the vendor app was done from a Mac. See the library's [pairing guide](https://github.com/b0dea/sagecoffee/blob/main/docs/pairing.md).
- Not tested: other machine models, the Breville and Lelit brands' accounts, the Android companion app, the Matter route.

## Credits

- **[Simon Green](https://github.com/simonjgreen)** wrote the original integration, [simonjgreen/sageha](https://github.com/simonjgreen/sageha), and the [sagecoffee](https://github.com/simonjgreen/sagecoffee) library under it. This project started from that work.
- **[claesmathias](https://github.com/claesmathias)**: two-step login, wake schedules, single-boiler machines, fault names, the self-healing state stream and the warm-up Live Activity.
- **[ITSpecialist111](https://github.com/ITSpecialist111)**: the Low Water sensor.
- **[borsic77](https://github.com/borsic77)**: the Oracle Jet findings behind its sensors-only support.
- **[zales](https://github.com/zales)**: handling of state reports that arrive out of order.
- **[b0dea](https://github.com/b0dea)** maintains this project: gathering the work above into one tested release, the fixes from reviewing it, diagnostics, machine events and notifications, and linking a machine without the vendor app.

[CREDITS.md](CREDITS.md) maps each feature to the pull request or project it came from.

## License

This project is licensed under the MIT License. The copyright of the original work stays with Simon Green; see [LICENSE](LICENSE).

## Disclaimer

This is an unofficial integration. It is not affiliated with, endorsed by, or supported by Breville or Sage. Use at your own risk.

It exists for interoperability: so that owners can use the connected features of machines they own with software of their choice. It contains no code, files or images from the vendor's apps or firmware, and it only talks to the vendor's service with the owner's own account. Using it may not be what the vendor's terms of service intend for that account; that choice is yours. Sage and Breville are trademarks of their owners and are named here only to say what the software works with.
