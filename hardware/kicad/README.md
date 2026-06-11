# VALBERG AC bridge KiCad v1

This folder contains the first PCB version of the validated VALBERG EX-AC12-21 bridge.

Generated files:

- `valberg-ac-bridge.kicad_pro`: KiCad project.
- `valberg-ac-bridge.kicad_pcb`: routed 2-layer through-hole PCB.
- `valberg-ac-bridge.kicad_sch`: compact design note schematic.
- `valberg-ac-bridge.pretty/`: local ESP32-S3 DevKit footprint.
- `bom.csv`: simple hand-assembly BOM.

Electrical design:

- `GPIO16` reads AC `SDA` through a `10k/20k` divider.
- `GPIO18` drives `IRIN` through `SN74AHCT125N` channel 1.
- `JP1` isolates AC `+5V` from board `+5V`; open it before USB flashing when the AC harness is connected.
- `J1` harness order: red `+5V`, blue `GND`, orange `SDA`, yellow `IRIN`.

Important mechanical check before ordering:

The ESP footprint assumes a 2x22 DevKit with 2.54 mm pitch and 25.4 mm row spacing. This matches "22 holes long, 11 holes wide" as a perfboard span. Measure the real ESP module with calipers before ordering. If your row spacing differs, change `ESP_LEFT_PINS`/`row_gap` in `generate_valberg_kicad.py`, regenerate, then recheck the PCB.

Suggested fab defaults:

- 2 layers.
- FR4, 1.6 mm.
- 1 oz copper.
- HASL lead-free or ENIG.
- Soldermask any color.
- No mains voltage on this board; it only connects to the AC logic harness.

Before fabrication:

1. Open the project in KiCad.
2. Refill zones.
3. Run DRC.
4. Check J1 pin order and ESP footprint against the real hardware.
5. Generate Gerbers and drill files from KiCad.
