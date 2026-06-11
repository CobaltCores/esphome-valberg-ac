# Home Assistant

Use the climate entity as the main automation interface.

## Primary entity

- `climate.climatiseur`: main command and state entity.

Home Assistant may assign a different entity ID depending on your language,
existing entities, and manual renames. Always check the actual IDs under
Settings -> Devices & services -> ESPHome -> Valberg AC -> Entities before
copying the examples below.

Expected modes:

- `off`
- `cool`
- `dry`
- `fan_only`

In the stock French Home Assistant climate UI, `fan_only` may be rendered as `Ventilation uniquement`.
That label comes from the Home Assistant frontend translation, not from ESPHome.
For a custom dashboard card, display `fan_only` as `Ventilation`.

Expected useful attributes:

- `temperature`: target temperature in cool mode, 16..31 C.
- `current_temperature`: temperature displayed by the AC when it is off. This is the AC internal/display sensor, not a trustworthy room sensor.
- `fan_mode`: `low`, `medium`, `high`.
- `swing_mode`: `off` or `vertical`.
- `hvac_action`: `off`, `idle`, `cooling`, `drying`, or `fan`.

Prefer this entity for automations:

- Set power/mode with `climate.set_hvac_mode`.
- Set target with `climate.set_temperature`.
- Set fan with `climate.set_fan_mode`.
- Set swing with `climate.set_swing_mode`.

## First Home Assistant checks

After the ESPHome device is discovered and added to Home Assistant, test the
low-level bridge before building automations.

Replace `climate.climatiseur` with your real entity ID if needed.

Fan-only test:

```yaml
action: climate.set_hvac_mode
target:
  entity_id: climate.climatiseur
data:
  hvac_mode: fan_only
```

Cool mode with compressor normally idle:

```yaml
action: climate.set_temperature
target:
  entity_id: climate.climatiseur
data:
  hvac_mode: cool
  temperature: 31
```

Cool mode with cooling request:

```yaml
action: climate.set_temperature
target:
  entity_id: climate.climatiseur
data:
  hvac_mode: cool
  temperature: 16
```

Power off:

```yaml
action: climate.set_hvac_mode
target:
  entity_id: climate.climatiseur
data:
  hvac_mode: "off"
```

Expected feedback:

- `binary_sensor.allume` follows the real AC power state after SDA resync.
- `binary_sensor.demande_froid` turns on only when the AC itself requests
  compressor/cooling. It can stay off for a while because of the AC's own
  compressor protection delays.
- `sensor.consigne` is only meaningful in cool mode.
- `sensor.temperature_ambiante_affichee` is mainly useful while the AC is off.

## Secondary public entities

These are the default object IDs from the development setup. Your Home Assistant
instance may prefix or rename them.

- `binary_sensor.allume`: decoded power state from the AC bus.
- `binary_sensor.demande_froid`: decoded cooling demand/compressor request from the AC bus.
- `sensor.consigne`: decoded bus target temperature. It is unknown outside cool mode.
- `sensor.temperature_ambiante_affichee`: temperature shown by the AC while off. Treat it as AC internal/display temperature; it can be biased by cold airflow around the unit.
- `binary_sensor.statut`: ESPHome device availability/status diagnostic.
- `button.redemarrer`: ESP restart diagnostic button.

## Recommended room regulation

Keep `climate.climatiseur` as the low-level AC bridge and create a separate Home Assistant `generic_thermostat` for room regulation.

Recommended shape:

- `target_sensor`: an external room sensor placed at living height, away from the AC airflow, sun, and cold/hot outside walls. Do not use `sensor.temperature_ambiante_affichee` for room regulation.
- `ac_mode: true`: the controlled switch is a cooling request.
- Preferred comfort band: start cooling at about `25 C`, stop cooling at about `22 C`.
- In `generic_thermostat` terms, this can be represented as `target_temp: 23.5`, `hot_tolerance: 1.5`, `cold_tolerance: 1.5`.
- `min_cycle_duration`: start around 5 minutes.
- `cycle_cooldown`: start around 5 minutes too; this is the off-to-on anti-short-cycle guard.

Use a template switch as the generic thermostat actuator:

- `turn_on`: set `climate.climatiseur` to cool mode and target `16 C`.
- `turn_off`: keep cool mode and set target `31 C`.
- Do not power-toggle the AC for normal regulation.
- The switch state should represent the desired cooling request, not `binary_sensor.demande_froid` directly.

Use `binary_sensor.demande_froid` only as closed-loop feedback:

- If the desired cooling switch has been on for 1-2 minutes, the room still needs cooling, and `binary_sensor.demande_froid` is still off, re-send the `16 C` command.
- Do not spam the AC; repeat at multi-minute intervals if needed.
- Expect short compressor protection delays. A delayed `Demande froid` is not automatically a failure.

## Example room thermostat YAML

This example keeps the AC in `cool` mode and modulates the AC setpoint instead
of power-toggling it:

- Cooling requested: send `Cool 16 C`.
- Cooling not requested: send `Cool 31 C`.

That lets the air conditioner manage its compressor normally while the fan can
continue running. Use the real `climate.climatiseur` entity directly if you want
manual Off/Dry/Fan control.

Edit these entity IDs before use:

- `climate.climatiseur`
- `sensor.room_temperature`
- `binary_sensor.demande_froid`

Put the example in `configuration.yaml` or in a Home Assistant package, then
restart Home Assistant or reload the relevant YAML integrations. The
`generic_thermostat` helper can also be created from the UI, but the YAML form
below keeps the recommended tolerances and anti-short-cycle settings explicit.

```yaml
input_boolean:
  valberg_cooling_request:
    name: Valberg cooling request

template:
  - switch:
      - name: "Valberg cooling request"
        unique_id: valberg_cooling_request
        state: "{{ is_state('input_boolean.valberg_cooling_request', 'on') }}"
        turn_on:
          - action: input_boolean.turn_on
            target:
              entity_id: input_boolean.valberg_cooling_request
          - action: climate.set_temperature
            target:
              entity_id: climate.climatiseur
            data:
              hvac_mode: cool
              temperature: 16
        turn_off:
          - action: input_boolean.turn_off
            target:
              entity_id: input_boolean.valberg_cooling_request
          - action: climate.set_temperature
            target:
              entity_id: climate.climatiseur
            data:
              hvac_mode: cool
              temperature: 31

climate:
  - platform: generic_thermostat
    name: Valberg room cooling
    unique_id: valberg_room_cooling
    heater: switch.valberg_cooling_request
    target_sensor: sensor.room_temperature
    ac_mode: true
    target_temp: 23.5
    cold_tolerance: 1.5
    hot_tolerance: 1.5
    min_cycle_duration:
      minutes: 5
    cycle_cooldown:
      minutes: 5
    initial_hvac_mode: "cool"
    precision: 0.5
    target_temp_step: 0.5
```

With `target_temp: 23.5`, `cold_tolerance: 1.5`, and `hot_tolerance: 1.5`,
the thermostat is intended to start cooling around `25 C` and stop around
`22 C`.

## Optional resend guard

The IRIN command path is one-way, so the command can theoretically be missed.
The SDA feedback makes this detectable. This automation re-sends `Cool 16 C`
only if Home Assistant still wants cooling and the AC has not reported cooling
demand after a delay.

```yaml
automation:
  - alias: "Valberg AC resend missed cooling request"
    id: valberg_ac_resend_missed_cooling_request
    mode: single
    triggers:
      - trigger: state
        entity_id: switch.valberg_cooling_request
        to: "on"
        for: "00:02:00"
      - trigger: time_pattern
        minutes: "/5"
    conditions:
      - condition: state
        entity_id: switch.valberg_cooling_request
        state: "on"
      - condition: state
        entity_id: binary_sensor.demande_froid
        state: "off"
      - condition: template
        value_template: >-
          {{ states('sensor.room_temperature') | float(0) >
             (state_attr('climate.valberg_room_cooling', 'temperature') | float(23.5)) + 0.5 }}
    actions:
      - action: climate.set_temperature
        target:
          entity_id: climate.climatiseur
        data:
          hvac_mode: cool
          temperature: 16
```

Do not add a fast retry loop. The AC may intentionally delay compressor start,
and repeated valid commands can still create unnecessary beeps.

## Simple dashboard

A minimal dashboard can expose only the useful entities:

```yaml
type: entities
title: Valberg AC
entities:
  - climate.climatiseur
  - climate.valberg_room_cooling
  - binary_sensor.allume
  - binary_sensor.demande_froid
  - sensor.consigne
  - sensor.temperature_ambiante_affichee
```

## Hidden diagnostics

The firmware still contains some raw/probe entities from the reverse-engineering phase. They are `internal` and normal firmware does not publish the noisy SDA frame text sensors.
Do not base normal automations on these:

- `IRIN raw/capture/decoded/summary`
- `IRIN last TX`
- `Telecommande etat voulu`
- `Mode`
- `Vitesse ventilateur`
- `Trame stable`
- `Trame capture`
- `Trame transition`

For a future reverse-engineering session, enable `publish_sda_frame_diagnostics` in `valberg-ac.yaml` and reflash. Keep those entities out of normal dashboards/automations.

## References

- Home Assistant Generic Thermostat: https://www.home-assistant.io/integrations/generic_thermostat/
- Home Assistant Template switch: https://www.home-assistant.io/integrations/template/
- Home Assistant Climate actions: https://www.home-assistant.io/integrations/climate/
