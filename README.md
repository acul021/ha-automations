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
