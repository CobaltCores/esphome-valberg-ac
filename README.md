# ESPHome Valberg AC

ESPHome firmware and hardware notes for controlling a **VALBERG EX-AC12-21** portable air conditioner from Home Assistant.

This project uses an ESP32-S3 connected to the air conditioner's low-voltage logic board:

- `GPIO16` reads the AC `SDA` state line through a resistor divider.
- `GPIO18` sends commands into `IRIN` through a `SN74AHCT125N` buffer.
- Home Assistant exposes a normal `climate` entity for mode, target temperature, fan speed and swing.

The result is a closed-loop integration: commands are sent through `IRIN`, then the real AC state is read back from `SDA`.

## Quick Start

1. Confirm that your unit is a `VALBERG EX-AC12-21` or a very similar rebadged
   portable AC. Other models may use different internal signals.
2. Build the low-voltage bridge from the wiring summary below, or use the KiCad
   PCB files in `hardware/kicad/`.
3. Copy `secrets.example.yaml` to `secrets.yaml` and fill in your Wi-Fi values.
4. Flash the ESP32-S3 with ESPHome:

   ```sh
   esphome run valberg-ac.yaml
   ```

5. Add the ESPHome device in Home Assistant.
6. Test `Fan`, `Off`, then `Cool 31 C`, then `Cool 16 C` from the main climate
   entity.
7. Use `docs/home-assistant.md` if you want room regulation with a separate
   temperature sensor and `generic_thermostat`.

## Status

Tested hardware:

- Air conditioner: `VALBERG EX-AC12-21`
- Controller: ESP32-S3 DevKit
- Firmware: ESPHome custom component in `components/valberg_ac/`

Known working features:

- Off / Cool / Dry / Fan modes
- Cool setpoint `16..31 C`
- Fan speed low / medium / high
- Vertical swing
- Cooling demand feedback
- Displayed ambient temperature while the AC is off

## Safety

This project only connects to low-voltage logic signals on the AC control board. Do **not** connect the ESP to mains voltage.

Before powering anything:

- Confirm the AC logic `+5V` and `GND` with a multimeter.
- Keep the ESP `3V3` pin away from the AC `+5V` rail.
- Do not connect `GPIO18` directly to `IRIN`; it must go through the `SN74AHCT125N` circuit.
- If the ESP is powered from the AC `+5V`, isolate that `+5V` line before USB flashing.

## Hardware

Main parts:

- ESP32-S3 DevKit
- `SN74AHCT125N` DIP-14
- Resistors: `10k`, `20k` or `18k`, `10k`, `1k`
- Capacitors: `100nF`, `470uF` or `1000uF >=16V`, optional second `100nF`
- 4-wire AC harness: `+5V`, `GND`, `SDA`, `IRIN`

See:

- `hardware/soldering-checklist.md` for the validated wiring.
- `hardware/kicad/` for the KiCad PCB v1 and Gerber zip.
- `docs/protocol.md` for the decoded IRIN and SDA protocol notes.

Reference photos:

![VALBERG control board overview](docs/images/control-board-overview.jpg)

![VALBERG signal point close-up](docs/images/control-board-signal-points.jpg)

The hand-wired prototype below is the real first working perfboard build, not a
soldering beauty contest. Use it for orientation; use the wiring checklist and
KiCad files as the electrical reference.

![Prototype top side](docs/images/prototype-top.jpg)

![Prototype solder side](docs/images/prototype-bottom.jpg)

## Wiring Summary

Power:

- AC `+5V` -> ESP `5V/VIN` through a removable jumper or switch.
- AC `GND` -> ESP `GND`.
- Add bulk capacitance across ESP `5V` and `GND`.

SDA read:

- AC `SDA` -> `10k` -> divider midpoint -> ESP `GPIO16`.
- Divider midpoint -> `20k` or `18k` -> `GND`.

IRIN transmit:

- `SN74AHCT125N` pin 14 -> `+5V`.
- `SN74AHCT125N` pin 7 -> `GND`.
- ESP `GPIO18` -> pin 1 `/1OE`.
- Pin 1 `/1OE` -> `10k` -> ESP `3V3`.
- Pin 2 `1A` -> `GND`.
- Pin 3 `1Y` -> `1k` -> AC `IRIN`.
- Unused `/OE` pins 4/10/13 -> `+5V`.
- Unused `A` pins 5/9/12 -> `GND`.
- Unused `Y` pins 6/8/11 are not connected.

## ESPHome Setup

This repository is a complete ESPHome project, not a Home Assistant custom
integration. Clone/copy the whole folder into the machine that runs ESPHome.

Copy the example secrets file:

```sh
cp secrets.example.yaml secrets.yaml
```

Windows PowerShell equivalent:

```powershell
Copy-Item .\secrets.example.yaml .\secrets.yaml
```

Edit `secrets.yaml`:

```yaml
wifi_ssid: "YOUR_WIFI_SSID"
wifi_password: "YOUR_WIFI_PASSWORD"
fallback_ap_password: "CHANGE_ME_8_CHARS_MIN"
```

Flash with ESPHome:

```sh
esphome run valberg-ac.yaml
```

If ESPHome is installed as a Python module:

```sh
python -m esphome run valberg-ac.yaml
```

For OTA updates, use the device name or IP shown by ESPHome or Home Assistant.

## Home Assistant

Use the main climate entity:

- `climate.climatiseur` with the default YAML, or the entity ID assigned by Home Assistant if you renamed it.

Useful secondary entities:

- Power feedback
- Cooling demand feedback
- Displayed ambient temperature while off
- Restart button

See `docs/home-assistant.md` for first checks, service-call examples, a
`generic_thermostat` room-control example, and an optional closed-loop resend
guard using the AC's `Demande froid` feedback.

## PCB

The KiCad PCB is in `hardware/kicad/`.

Included files:

- KiCad project and PCB source.
- `valberg-ac-bridge-gerbers.zip` for fabrication preview/upload.
- `bom.csv`.
- `drc-errors.rpt` showing `0 DRC errors` and `0 unconnected pads` at the time of export.

Important: verify the ESP32-S3 DevKit footprint against your real module before ordering. The PCB assumes a 2x22 DevKit header with 2.54 mm pitch and 25.4 mm row spacing.

## Compatibility

Only the VALBERG EX-AC12-21 has been tested. Similar portable AC units,
especially Electra-style rebadged models, may share the same internal protocol,
but this is not confirmed.

If this works on another model, please open an issue with the exact brand,
model, board photos, and any required firmware changes. Compatibility should be
confirmed by real hardware reports, not assumed from branding alone.

## Troubleshooting

No Home Assistant entities:

- Check that the ESPHome device is online and that Home Assistant has added the
  ESPHome integration for it.
- Check `secrets.yaml`; it is intentionally not committed.

Commands do not make the AC beep:

- Recheck the `IRIN` harness wire and the `SN74AHCT125N` wiring.
- Confirm `GPIO18` only goes to pin 1 `/1OE`, never directly to `IRIN`.
- Confirm pin 14 of the `SN74AHCT125N` has `+5V` and pin 7 has `GND`.

State feedback does not update:

- Recheck the `SDA` harness wire and the `10k/20k` or `10k/18k` divider.
- Confirm the divider midpoint goes to ESP `GPIO16`.
- The AC state can take a few seconds to resync after a command.

ESP reboots or drops offline when powered from the AC:

- Add or improve the `470uF`/`1000uF` bulk capacitor and `100nF` capacitor near
  the ESP.
- Use a removable jumper/switch on the AC `+5V` line and do not backfeed the AC
  board while USB is connected.

## License

MIT. See `LICENSE`.
