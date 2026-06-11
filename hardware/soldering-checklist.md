# VALBERG bridge soldering checklist

Final proto-board for the VALBERG EX-AC12-21 ESPHome bridge.

Purpose:

- Read the AC real state from `SDA` on ESP `GPIO16`.
- Drive the AC `IRIN` command input from ESP `GPIO18` through a `SN74AHCT125N`.
- Power the ESP from the AC logic `+5V` net in normal use, using insulated jumpers rather than long solder rails.

## Reference photos

Control board overview:

![VALBERG control board overview](../docs/images/control-board-overview.jpg)

Signal point close-up. Use the silkscreen labels on your own board and verify
with a meter before soldering:

![VALBERG signal point close-up](../docs/images/control-board-signal-points.jpg)

Prototype top side:

The prototype shown here is the real first working perfboard build, not a
soldering beauty contest. Use the photos to recognize the layout and parts; use
the netlist below as the source of truth.

![Prototype top side](../docs/images/prototype-top.jpg)

Prototype solder side:

![Prototype solder side](../docs/images/prototype-bottom.jpg)

## Parts

- ESP32-S3 DevKit.
- `SN74AHCT125N` DIP-14.
- R1 `10k`: top resistor for the SDA divider.
- R2 `20k` ideal for the SDA divider. `18k` is also safe. `22k` is acceptable but gives a slightly higher GPIO voltage.
- R3 `10k`: pull-up from `/1OE` to ESP `3V3`.
- R4 `1k`: series resistor from buffer output to AC `IRIN`.
- C1 `100nF`: decoupling capacitor for the `SN74AHCT125N`.
- C2 `470uF` or `1000uF`, `16V` or `25V`: bulk capacitor across `+5V` and `GND` near the ESP.
- C3 `100nF`: ceramic capacitor across `+5V` and `GND` near the ESP.
- Strongly recommended: jumper or switch on `+5V AC -> ESP VIN/5V` so USB flashing cannot backfeed the AC board.

## Power

Current AC-board harness colors:

- Blue -> `GND`.
- Red -> `+5V`.
- Yellow -> `IRIN`.
- Orange -> `SDA`.

- `+5V AC` -> ESP `VIN/5V` with an insulated jumper.
- `GND AC` -> ESP `GND` with an insulated jumper.
- ESP `VIN/5V` -> `SN74AHCT125N` pin 14 `VCC` with an insulated jumper.
- ESP `GND` -> `SN74AHCT125N` pin 7 `GND` with an insulated jumper.
- Do not make full-row solder rails unless you later add flux and deliberately redesign the board around rails.

## ESP placement on the real-size DIYLC board

- ESP footprint: `L2` to `U23`.
- Useful ESP pin row: `L2..L23`, mirrored to match the solder-side orientation.
- Pin order on row `L`: `GND`, `5Vin`, `?`, `13`, `12`, `11`, `10`, `9`, `46`, `3`, `8`, `18`, `17`, `16`, `15`, `7`, `6`, `5`, `4`, `RST`, `3V3`, `3V3`.
- Used pins: `L15 = GPIO16/SDA`, `L13 = GPIO18/IR enable`, `L3 = 5Vin`, `L2 = GND`, `L22/L23 = 3V3`.
- Row `U2..U23` is the unused ESP edge.

## SDA read path

- `SDA AC` -> R1 `10k` -> divider midpoint.
- Divider midpoint -> ESP `GPIO16`.
- Divider midpoint -> R2 -> `GND` net.

R2 choices:

- `20k`: ideal target, gives about `3.33V` from a `5V` SDA signal.
- `18k`: safer low option, gives about `3.21V`.
- `22k`: acceptable if used, gives about `3.44V`; verify the AC `SDA` high level with a meter.

## IRIN drive path through SN74AHCT125N

- ESP `GPIO18` -> `SN74AHCT125N` pin 1 `/1OE`.
- `SN74AHCT125N` pin 1 `/1OE` -> R3 `10k` -> ESP `3V3`.
- `SN74AHCT125N` pin 2 `1A` -> `GND` net.
- `SN74AHCT125N` pin 3 `1Y` -> R4 `1k` -> AC `IRIN`.

Important behavior:

- ESP `GPIO18` must not connect directly to AC `IRIN`.
- `GPIO18` only enables the buffer.
- Because pin 2 `1A` is tied to `GND`, enabling the buffer pulls `IRIN` low through a 5V-compatible output stage.
- The `/1OE` pull-up goes to ESP `3V3`, not `+5V`, because it is also connected to the ESP GPIO.

## Unused SN74AHCT125N channels

- Pins 4, 10, 13 (`/OE`) -> `+5V` net.
- Pins 5, 9, 12 (`A`) -> `GND` net.
- Pins 6, 8, 11 (`Y`) -> not connected.

## Capacitors

- C1 `100nF`: directly between `SN74AHCT125N` pin 14 and pin 7, as close to the chip as practical.
- C2 electrolytic bulk capacitor: between ESP `VIN/5V` and `GND` near the ESP.
  - C2 `+` leg -> `+5V`.
  - C2 `-` leg -> `GND`.
- C3 `100nF`: between ESP `VIN/5V` and `GND` near the ESP.

The capacitors are in parallel across the power net. The ESP power signal does not pass through them.

## Pre-power checks

Before connecting to the AC board:

- No short between `+5V` and `GND`.
- ESP `GPIO18` is not directly continuous to AC `IRIN`; it must pass through `SN74AHCT125N` pin 1/2/3 logic and R4.
- `SN74AHCT125N` pin 14 has continuity to ESP `VIN/5V` and AC `+5V`.
- `SN74AHCT125N` pin 7 has continuity to ESP `GND` and AC `GND`.
- `SN74AHCT125N` pin 1 has continuity to ESP `GPIO18`.
- R3 connects pin 1 `/1OE` to ESP `3V3`, not to `+5V`.
- R4 is between pin 3 `1Y` and AC `IRIN`.
- Divider midpoint connects to ESP `GPIO16`.
- R1 is on the `SDA AC` side of the divider.
- R2 is on the `GND` side of the divider.

Before USB flashing:

- Open/remove the `+5V AC -> ESP VIN/5V` jumper if the AC board is connected.
- Keep `GND` common only if needed for measurement/debug.

After powering from the AC board:

- Measure about `5V` between board `+5V` and `GND`.
- Measure about `5V` on `SN74AHCT125N` pin 14 relative to pin 7.
- Measure about `3.3V` on ESP `3V3`.
- In idle, `/1OE` should be high around `3.3V`.
