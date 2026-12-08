# ha-automations

Blueprints and a small custom integration for Home Assistant.

## Automation Memory (integration)

`custom_components/automation_memory`

Key-value storage that automations can write to and read from. Each memory is a sensor. Its state is the number of stored keys, and the `data` attribute shows all keys and values. The data lives in `.storage`, survives restarts, and is not written to the recorder history.

Actions:

| Action | Fields | Result |
|---|---|---|
| `automation_memory.set` | `entity_id`, `key`, `value` | Stores any value (text, number, list, mapping) under the key. |
| `automation_memory.get` | `entity_id`, `key`, `default` (optional) | Returns `key`, `value` and `found`. Use with `response_variable`. |
| `automation_memory.delete` | `entity_id`, `key` | Removes the key. A missing key is not an error. |

Example:

```yaml
- action: automation_memory.set
  data:
    entity_id: sensor.heizung_merker
    key: "{{ this.entity_id }}"
    value: {climate.living_room: eco}
- action: automation_memory.get
  data:
    entity_id: sensor.heizung_merker
    key: "{{ this.entity_id }}"
  response_variable: memory
```

### Installation

1. In HACS, open the menu, choose "Custom repositories", add `https://github.com/acul021/ha-automations` with type "Integration", and download "Automation Memory".
2. Restart Home Assistant.
3. Settings → Devices & services → Helpers → Create helper → Automation Memory. Pick a name. The name becomes the sensor's entity ID, for example "Heizung Merker" becomes `sensor.heizung_merker`.

## Blueprints

### Danfoss Ally external temperature

`blueprints/automation/acul021/danfoss_ally_external_temperature.yaml`

Writes the temperature of a room sensor to the external temperature number entity of one or more Danfoss Ally thermostats. It works with ZHA and Zigbee2MQTT because it only calls `number.set_value`.

With `radiator_covered` on, the Ally needs a new value at most every 30 minutes and no more often than every 5 minutes. After 35 minutes without one it uses its own sensor again. The automation writes on every new sensor value, at an interval of 5, 10 or 15 minutes (default 15), and after a Home Assistant start. At 15 minutes one lost write still leaves the next one within 30 minutes.

All selected thermostats get the value of the same sensor, so create one automation per room. A thermostat that does not answer does not stop the others.

Import URL:

```
https://github.com/acul021/ha-automations/blob/main/blueprints/automation/acul021/danfoss_ally_external_temperature.yaml
```

### Danfoss Ally load balancing

`blueprints/automation/acul021/danfoss_ally_load_balancing.yaml`

Spreads the heat demand of a room over all its Danfoss Ally thermostats, as section 2.2 of the Danfoss Ally feature catalogue describes. Every 15 minutes and after a Home Assistant start, the automation averages the "load estimate" sensors of the room and writes the mean to the "load room mean" number of each Ally.

The mean leaves out values below -500 (including -8000, which means invalid), unavailable sensors and values the Ally has not reported for more than 90 minutes. Without any valid value the automation writes -8000, which switches load balancing off. An Ally that gets no mean for 90 minutes goes back to normal mode on its own.

Use it only in rooms with two or more Allys, and leave "load balancing enable" on (the default). Better Thermostat does not write the load room mean, so the blueprint works next to it.

Import URL:

```
https://github.com/acul021/ha-automations/blob/main/blueprints/automation/acul021/danfoss_ally_load_balancing.yaml
```

### Danfoss Ally time sync for ZHA

`blueprints/automation/acul021/danfoss_ally_zha_time_sync.yaml`

Writes the time to Danfoss Ally thermostats and white labels such as Popp that are paired through ZHA. The Ally has no clock source of its own and loses the time at every battery change, OTA update and reset. Without it, the weekly schedule does not work, and valve exercise and the automatic adaptation run do not happen at the right time (Danfoss Ally feature catalogue, section 1.2). ZHA shows this as `invalid_clock_information` on the software error sensor.

The ZHA quirk writes the time only at pairing and at "Reconfigure". It writes no daylight saving time attributes, and it takes the time zone from Python's `time.timezone`, which counts seconds west of UTC while Zigbee counts east. The blueprint writes all six attributes of the Time cluster (0x000A) with `zha.set_zigbee_cluster_attribute` after every Home Assistant start and once a day, the way Zigbee2MQTT does. Daylight saving time follows the EU rule: from the last Sunday of March to the last Sunday of October, both at 01:00 UTC.

Zigbee2MQTT also writes the time when a device announces itself, for example after a battery change. ZHA has no trigger for that. Instead, the blueprint optionally takes the software error sensors of the thermostats. As soon as one of them reports `invalid_clock_information`, that thermostat gets the time right away.

Zigbee2MQTT sets the time on its own, so the blueprint is only for ZHA.

Import URL:

```
https://github.com/acul021/ha-automations/blob/main/blueprints/automation/acul021/danfoss_ally_zha_time_sync.yaml
```

### Better Thermostat preset schedule

`blueprints/automation/acul021/better_thermostat_preset_schedule.yaml`

Based on the [Better Thermostat night mode blueprint](https://github.com/KartoffelToby/better_thermostat/blob/master/blueprints/night_mode.yaml). It sets a preset on Better Thermostat entities while a schedule helper is on.

Differences from the original:

- The preset comes from the additional data of the active schedule block, for example `preset: eco`. The key is configurable (default `preset`). Blocks without it use the default preset.
- With an Automation Memory sensor, each thermostat gets back the preset it had before the schedule started. Without one, it gets "none" like in the original. Several automations can share one memory, because each stores its data under its own entity ID.
- A preset set by hand while the schedule is on stays until the next block with a different preset. At that block change the automation stores the hand-set preset as the previous one and sets the preset of the new block. If the schedule ends first, the hand-set preset stays.
- Thermostats on one of the "do not activate on" presets keep their preset. With a memory, they get whichever of their own preset and the schedule preset has the lower temperature.
- Thermostats that are switched off are left alone.

Import it in Home Assistant under Settings → Automations & scenes → Blueprints → Import blueprint with this URL:

```
https://github.com/acul021/ha-automations/blob/main/blueprints/automation/acul021/better_thermostat_preset_schedule.yaml
```

Enable all presets you use in the Better Thermostat options.

## Tests

The tests run the integration and the blueprint (as a real automation, against a simulated Better Thermostat entity) in a Home Assistant test instance.

```sh
pip install pytest-homeassistant-custom-component
pytest
```
