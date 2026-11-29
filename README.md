# ha-automations

Blueprints and automations for Home Assistant.

## Blueprints

### Better Thermostat night mode

`blueprints/automation/acul021/better_thermostat_night_mode.yaml`

Based on the [Better Thermostat night mode blueprint](https://github.com/KartoffelToby/better_thermostat/blob/master/blueprints/night_mode.yaml). It sets a night preset while a schedule helper is on and sets "none" when the schedule ends.

Differences from the original:

- The night preset comes from the additional data of the active schedule block, for example `preset: eco`. The key is configurable (default `preset`). Blocks without it use the default night preset.
- Thermostats on one of the "do not activate on" presets keep their preset. With a memory helper, they get whichever of their own preset and the night preset has the lower temperature, and get their own preset back when the night ends.
- When the night ends, only thermostats still on the night preset change, so a preset set by hand during the night stays.
- Thermostats that are switched off are left alone.

Setup:

1. Enable all presets you use in the Better Thermostat options.
2. Optional: create a text helper (`input_text`) with a maximum length of 255 as the memory helper. It stores a JSON object of thermostat and preset, which fits about five thermostats.
3. Copy the file to `config/blueprints/automation/acul021/` in Home Assistant and reload automations.
4. Create an automation from the blueprint.
