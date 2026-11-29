# ha-automations

Blueprints and automations for Home Assistant.

## Blueprints

### Better Thermostat preset schedule

`blueprints/automation/acul021/better_thermostat_preset_schedule.yaml`

Based on the [Better Thermostat night mode blueprint](https://github.com/KartoffelToby/better_thermostat/blob/master/blueprints/night_mode.yaml). It sets a preset on Better Thermostat entities while a schedule helper is on.

Differences from the original:

- The preset comes from the additional data of the active schedule block, for example `preset: eco`. The key is configurable (default `preset`). Blocks without it use the default preset.
- With the memory sensor, each thermostat gets back the preset it had before the schedule started. Without it, it gets "none" like in the original.
- A preset set by hand while the schedule is on stays.
- Thermostats on one of the "do not activate on" presets keep their preset. With the memory sensor, they get whichever of their own preset and the schedule preset has the lower temperature.
- Thermostats that are switched off are left alone.

#### Memory sensor

`packages/bt_preset_schedule_memory.yaml`

A trigger-based template sensor. Every automation created from the blueprint fires the event `bt_preset_schedule_memory` with its entity ID and the previous presets of its thermostats, and the sensor keeps one entry per automation in its `presets` attribute. The blueprint finds the sensor by its `bt_preset_schedule_memory` attribute, so you create it once for all automations. Create only one.

#### Setup

1. Enable all presets you use in the Better Thermostat options.
2. Optional: add the memory sensor. Either copy `packages/bt_preset_schedule_memory.yaml` into your packages folder (`homeassistant: packages: !include_dir_named packages` in `configuration.yaml`), or paste its `template:` section into `configuration.yaml`. Then restart Home Assistant or reload template entities.
3. Copy the blueprint to `config/blueprints/automation/acul021/` and reload automations.
4. Create an automation from the blueprint.
