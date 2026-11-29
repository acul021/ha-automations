# ha-automations

Blueprints and automations for Home Assistant.

## Blueprints

### Better Thermostat preset schedule

`blueprints/automation/acul021/better_thermostat_preset_schedule.yaml`

Based on the [Better Thermostat night mode blueprint](https://github.com/KartoffelToby/better_thermostat/blob/master/blueprints/night_mode.yaml). It sets a preset on Better Thermostat entities while a schedule helper is on.

Differences from the original:

- The preset comes from the additional data of the active schedule block, for example `preset: eco`. The key is configurable (default `preset`). Blocks without it use the default preset.
- With a memory helper, each thermostat gets back the preset it had before the schedule started. Without one, it gets "none" like in the original.
- A preset set by hand while the schedule is on stays.
- Thermostats on one of the "do not activate on" presets keep their preset. With a memory helper, they get whichever of their own preset and the schedule preset has the lower temperature.
- Thermostats that are switched off are left alone.

Setup:

1. Enable all presets you use in the Better Thermostat options.
2. Optional: create a text helper (`input_text`) with a maximum length of 255 as the memory helper. It stores a JSON object with the previous preset of each thermostat that was not on "none". That fits about five thermostats.
3. Copy the file to `config/blueprints/automation/acul021/` in Home Assistant and reload automations.
4. Create an automation from the blueprint.
