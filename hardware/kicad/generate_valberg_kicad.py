from __future__ import annotations

import csv
import json
import uuid
from pathlib import Path


PROJECT = "valberg-ac-bridge"
OUT_DIR = Path(__file__).resolve().parent
PRETTY_DIR = OUT_DIR / f"{PROJECT}.pretty"
NS = uuid.uuid5(uuid.NAMESPACE_URL, "esphome-valberg-ac/valberg-ac-bridge")
FP_LINE_COUNTER = 0


NETS = {
    "": 0,
    "GND": 1,
    "AC_5V": 2,
    "+5V": 3,
    "+3V3": 4,
    "SDA_AC": 5,
    "SDA_DIV": 6,
    "IRIN_AC": 7,
    "IR_EN": 8,
    "IRIN_DRV": 9,
}


ESP_LEFT_PINS = [
    ("L2", "GND", "GND"),
    ("L3", "5VIN", "+5V"),
    ("L4", "NC?", ""),
    ("L5", "GPIO13", ""),
    ("L6", "GPIO12", ""),
    ("L7", "GPIO11", ""),
    ("L8", "GPIO10", ""),
    ("L9", "GPIO9", ""),
    ("L10", "GPIO46", ""),
    ("L11", "GPIO3", ""),
    ("L12", "GPIO8", ""),
    ("L13", "GPIO18_IR_EN", "IR_EN"),
    ("L14", "GPIO17", ""),
    ("L15", "GPIO16_SDA", "SDA_DIV"),
    ("L16", "GPIO15", ""),
    ("L17", "GPIO7", ""),
    ("L18", "GPIO6", ""),
    ("L19", "GPIO5", ""),
    ("L20", "GPIO4", ""),
    ("L21", "RST", ""),
    ("L22", "3V3", "+3V3"),
    ("L23", "3V3", "+3V3"),
]


def kid(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def net_attr(net_name: str) -> str:
    if not net_name:
        return ""
    return f' (net {NETS[net_name]} "{net_name}")'


def effects(size: float = 1.0, justify: str | None = None) -> str:
    just = f" (justify {justify})" if justify else ""
    return f'(effects (font (size {size:.2f} {size:.2f}) (thickness {size * 0.12:.3f})){just})'


def property_line(name: str, value: str, x: float, y: float, layer: str = "F.SilkS", size: float = 1.0) -> str:
    return f'    (property "{name}" "{value}" (at {x:.2f} {y:.2f} 0) (layer "{layer}") {effects(size)})'


def pad(
    num: str,
    kind: str,
    shape: str,
    x: float,
    y: float,
    sx: float,
    sy: float,
    drill: float | None,
    net_name: str = "",
    pinfunction: str = "",
) -> str:
    drill_txt = f" (drill {drill:.2f})" if drill else ""
    pin_txt = f' (pinfunction "{pinfunction}") (pintype "passive")' if pinfunction else ""
    return (
        f'    (pad "{num}" {kind} {shape} (at {x:.2f} {y:.2f}) '
        f'(size {sx:.2f} {sy:.2f}){drill_txt} (layers "*.Cu" "*.Mask")'
        f'{net_attr(net_name)}{pin_txt})'
    )


def line(layer: str, x1: float, y1: float, x2: float, y2: float, width: float = 0.12) -> str:
    global FP_LINE_COUNTER
    FP_LINE_COUNTER += 1
    return (
        f'    (fp_line (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f}) '
        f'(stroke (width {width:.2f}) (type solid)) (layer "{layer}") '
        f'(uuid "{kid(f"fp-line-{FP_LINE_COUNTER}-{layer}-{x1}-{y1}-{x2}-{y2}")}"))'
    )


def footprint_header(name: str, ref: str, value: str, x: float, y: float, rot: float = 0.0) -> list[str]:
    return [
        f'  (footprint "{name}"',
        '    (layer "F.Cu")',
        f'    (uuid "{kid(f"footprint-{ref}")}")',
        f"    (at {x:.2f} {y:.2f} {rot:.1f})",
        property_line("Reference", ref, 0, -2.2, size=1.0),
        property_line("Value", value, 0, 2.2, size=0.8),
        "    (attr through_hole)",
    ]


def text(ref: str, value: str, x: float, y: float, layer: str = "F.SilkS", size: float = 0.9) -> str:
    return (
        f'    (fp_text user "{value}" (at {x:.2f} {y:.2f} 0) (layer "{layer}") '
        f'{effects(size, "left")})'
    )


def pin_header_1x(ref: str, value: str, x: float, y: float, pins: list[tuple[str, str, str]]) -> str:
    rows = footprint_header("Connector_PinHeader_2.54mm:PinHeader_1x%02d_P2.54mm_Vertical" % len(pins), ref, value, x, y)
    rows += [
        line("F.SilkS", -1.25, -1.25, 1.25, -1.25),
        line("F.SilkS", 1.25, -1.25, 1.25, (len(pins) - 1) * 2.54 + 1.25),
        line("F.SilkS", 1.25, (len(pins) - 1) * 2.54 + 1.25, -1.25, (len(pins) - 1) * 2.54 + 1.25),
        line("F.SilkS", -1.25, (len(pins) - 1) * 2.54 + 1.25, -1.25, -1.25),
    ]
    for i, (num, name, net_name) in enumerate(pins):
        shape = "rect" if i == 0 else "circle"
        rows.append(pad(num, "thru_hole", shape, 0, i * 2.54, 1.80, 1.80, 1.00, net_name, name))
        rows.append(text(f"{ref}-{num}", name, 2.1, i * 2.54 + 0.1, size=0.65))
    rows.append("  )")
    return "\n".join(rows)


def jumper_1x2(ref: str, value: str, x: float, y: float) -> str:
    rows = footprint_header("Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", ref, value, x, y)
    rows += [
        line("F.SilkS", -1.25, -1.25, 1.25, -1.25),
        line("F.SilkS", 1.25, -1.25, 1.25, 3.79),
        line("F.SilkS", 1.25, 3.79, -1.25, 3.79),
        line("F.SilkS", -1.25, 3.79, -1.25, -1.25),
        pad("1", "thru_hole", "rect", 0, 0, 1.80, 1.80, 1.00, "AC_5V", "AC +5V"),
        pad("2", "thru_hole", "circle", 0, 2.54, 1.80, 1.80, 1.00, "+5V", "BOARD +5V"),
        text(f"{ref}-warn", "OPEN BEFORE USB", 2.0, 1.3, size=0.6),
    ]
    rows.append("  )")
    return "\n".join(rows)


def resistor(ref: str, value: str, x: float, y: float, net1: str, net2: str, rot: float = 0.0) -> str:
    rows = footprint_header("Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal", ref, value, x, y, rot)
    rows += [
        line("F.SilkS", -3.00, -1.00, 3.00, -1.00),
        line("F.SilkS", 3.00, -1.00, 3.00, 1.00),
        line("F.SilkS", 3.00, 1.00, -3.00, 1.00),
        line("F.SilkS", -3.00, 1.00, -3.00, -1.00),
        pad("1", "thru_hole", "circle", -3.81, 0, 1.60, 1.60, 0.80, net1),
        pad("2", "thru_hole", "circle", 3.81, 0, 1.60, 1.60, 0.80, net2),
    ]
    rows.append("  )")
    return "\n".join(rows)


def ceramic_cap(ref: str, value: str, x: float, y: float, net1: str, net2: str, rot: float = 0.0) -> str:
    rows = footprint_header("Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm", ref, value, x, y, rot)
    rows += [
        line("F.SilkS", -1.80, -0.90, 1.80, -0.90),
        line("F.SilkS", 1.80, -0.90, 1.80, 0.90),
        line("F.SilkS", 1.80, 0.90, -1.80, 0.90),
        line("F.SilkS", -1.80, 0.90, -1.80, -0.90),
        pad("1", "thru_hole", "circle", -1.25, 0, 1.50, 1.50, 0.80, net1),
        pad("2", "thru_hole", "circle", 1.25, 0, 1.50, 1.50, 0.80, net2),
    ]
    rows.append("  )")
    return "\n".join(rows)


def electrolytic_cap(ref: str, value: str, x: float, y: float, net_plus: str, net_minus: str) -> str:
    rows = footprint_header("Capacitor_THT:CP_Radial_D10.0mm_P5.00mm", ref, value, x, y)
    rows += [
        '    (fp_circle (center 0 0) (end 5.00 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS") '
        f'(uuid "{kid(f"circle-{ref}")}"))',
        text(f"{ref}-plus", "+", -3.2, -2.6, size=1.0),
        pad("1", "thru_hole", "rect", -2.50, 0, 2.00, 2.00, 1.00, net_plus, "+"),
        pad("2", "thru_hole", "circle", 2.50, 0, 2.00, 2.00, 1.00, net_minus, "-"),
    ]
    rows.append("  )")
    return "\n".join(rows)


def dip14(ref: str, value: str, x: float, y: float) -> str:
    pin_nets = {
        "1": ("1OE", "IR_EN"),
        "2": ("1A", "GND"),
        "3": ("1Y", "IRIN_DRV"),
        "4": ("2OE", "+5V"),
        "5": ("2A", "GND"),
        "6": ("2Y", ""),
        "7": ("GND", "GND"),
        "8": ("3Y", ""),
        "9": ("3A", "GND"),
        "10": ("3OE", "+5V"),
        "11": ("4Y", ""),
        "12": ("4A", "GND"),
        "13": ("4OE", "+5V"),
        "14": ("VCC", "+5V"),
    }
    rows = footprint_header("Package_DIP:DIP-14_W7.62mm", ref, value, x, y)
    rows += [
        line("F.SilkS", -4.60, -8.60, 4.60, -8.60),
        line("F.SilkS", 4.60, -8.60, 4.60, 8.60),
        line("F.SilkS", 4.60, 8.60, -4.60, 8.60),
        line("F.SilkS", -4.60, 8.60, -4.60, -8.60),
        '    (fp_arc (start -1.20 -8.60) (mid 0 -7.60) (end 1.20 -8.60) '
        f'(stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{kid("dip-notch")}"))',
    ]
    for i in range(7):
        num = str(i + 1)
        fn, nn = pin_nets[num]
        rows.append(pad(num, "thru_hole", "rect" if num == "1" else "circle", -3.81, -7.62 + i * 2.54, 1.70, 1.70, 0.80, nn, fn))
    for i, num in enumerate(["14", "13", "12", "11", "10", "9", "8"]):
        fn, nn = pin_nets[num]
        rows.append(pad(num, "thru_hole", "circle", 3.81, -7.62 + i * 2.54, 1.70, 1.70, 0.80, nn, fn))
    rows.append("  )")
    return "\n".join(rows)


def esp_footprint(ref: str, value: str, x: float, y: float, with_nets: bool = True) -> str:
    name = "valberg_ac:ESP32S3_DevKit_2x22_W25.4mm"
    rows = footprint_header(name, ref, value, x, y)
    rows += [
        line("F.SilkS", -30.00, -16.20, 30.00, -16.20),
        line("F.SilkS", 30.00, -16.20, 30.00, 16.20),
        line("F.SilkS", 30.00, 16.20, -30.00, 16.20),
        line("F.SilkS", -30.00, 16.20, -30.00, -16.20),
        text("esp-note-1", "ESP32-S3 DevKit, 2x22, row spacing 25.4mm", -29.0, -14.2, size=0.75),
        text("esp-note-2", "Verify real module before ordering PCB", -29.0, 14.4, size=0.75),
        text("esp-usb", "USB / antenna side", -8.5, -18.0, size=0.75),
    ]
    start_x = -26.67
    pitch = 2.54
    row_gap = 25.40
    for i, (pad_id, label, net_name) in enumerate(ESP_LEFT_PINS):
        xpad = start_x + i * pitch
        net_name = net_name if with_nets else ""
        rows.append(pad(pad_id, "thru_hole", "rect" if i == 0 else "circle", xpad, row_gap / 2, 1.80, 1.80, 1.00, net_name, label))
        if label in {"5VIN", "GND", "GPIO18_IR_EN", "GPIO16_SDA", "3V3"}:
            rows.append(text(f"esp-l-{pad_id}", label.replace("_", " "), xpad - 1.4, row_gap / 2 + 2.2, size=0.55))
    for i in range(22):
        xpad = start_x + i * pitch
        pad_id = f"R{i + 2}"
        rows.append(pad(pad_id, "thru_hole", "circle", xpad, -row_gap / 2, 1.80, 1.80, 1.00, "", "unused_edge"))
    rows.append("  )")
    return "\n".join(rows)


def segment(net_name: str, x1: float, y1: float, x2: float, y2: float, width: float = 0.45, layer: str = "B.Cu") -> str:
    return (
        f'  (segment (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f}) '
        f'(width {width:.2f}) (layer "{layer}") (net {NETS[net_name]}) (uuid "{kid(f"seg-{net_name}-{x1}-{y1}-{x2}-{y2}-{layer}")}"))'
    )


def via(net_name: str, x: float, y: float, drill: float = 0.40, size: float = 0.80) -> str:
    return (
        f'  (via (at {x:.2f} {y:.2f}) (size {size:.2f}) (drill {drill:.2f}) '
        f'(layers "F.Cu" "B.Cu") (net {NETS[net_name]}) (uuid "{kid(f"via-{net_name}-{x}-{y}")}"))'
    )


def gr_text(label: str, x: float, y: float, size: float = 1.0, layer: str = "F.SilkS", rot: float = 0.0) -> str:
    return (
        f'  (gr_text "{label}" (at {x:.2f} {y:.2f} {rot:.1f}) (layer "{layer}") '
        f'(uuid "{kid(f"grtext-{label}-{x}-{y}")}") {effects(size)})'
    )


def make_pcb() -> str:
    footprints = [
        pin_header_1x(
            "J1",
            "AC harness",
            10.00,
            15.00,
            [
                ("1", "RED +5V IN", "AC_5V"),
                ("2", "BLUE GND", "GND"),
                ("3", "ORANGE SDA", "SDA_AC"),
                ("4", "YELLOW IRIN", "IRIN_AC"),
            ],
        ),
        jumper_1x2("JP1", "5V isolate", 22.00, 15.00),
        dip14("U1", "SN74AHCT125N", 38.00, 22.00),
        esp_footprint("U2", "ESP32-S3 DevKit", 90.00, 42.00, True),
        resistor("R1", "10k", 20.00, 33.00, "SDA_AC", "SDA_DIV"),
        resistor("R2", "20k", 28.00, 38.00, "SDA_DIV", "GND"),
        resistor("R3", "10k", 52.00, 15.00, "+3V3", "IR_EN"),
        resistor("R4", "1k", 22.00, 22.00, "IRIN_AC", "IRIN_DRV"),
        ceramic_cap("C1", "100nF", 50.00, 26.00, "+5V", "GND"),
        electrolytic_cap("C2", "1000uF 16V", 60.00, 62.00, "+5V", "GND"),
        ceramic_cap("C3", "100nF", 70.00, 62.00, "+5V", "GND"),
    ]

    tracks = [
        # AC 5V enters JP1 first; JP1 can be opened before USB flashing.
        segment("AC_5V", 10.00, 15.00, 22.00, 15.00, 0.70),
        # Board +5V. Keep away from DIP pads of other nets.
        segment("+5V", 22.00, 17.54, 30.00, 17.54, 0.80, "F.Cu"),
        segment("+5V", 30.00, 17.54, 30.00, 10.00, 0.80, "F.Cu"),
        segment("+5V", 30.00, 10.00, 121.00, 10.00, 0.80, "F.Cu"),
        segment("+5V", 121.00, 10.00, 121.00, 68.00, 0.80, "F.Cu"),
        segment("+5V", 121.00, 68.00, 57.50, 68.00, 0.80, "F.Cu"),
        segment("+5V", 65.87, 68.00, 65.87, 54.70, 0.80, "F.Cu"),
        segment("+5V", 57.50, 68.00, 57.50, 62.00, 0.80, "F.Cu"),
        segment("+5V", 68.75, 68.00, 68.75, 62.00, 0.60, "F.Cu"),
        segment("+5V", 41.81, 10.00, 41.81, 16.92, 0.70, "F.Cu"),
        segment("+5V", 41.81, 14.38, 46.00, 14.38, 0.60, "F.Cu"),
        segment("+5V", 46.00, 14.38, 46.00, 26.00, 0.60, "F.Cu"),
        segment("+5V", 46.00, 24.54, 41.81, 24.54, 0.60, "F.Cu"),
        segment("+5V", 46.00, 26.00, 48.75, 26.00, 0.60, "F.Cu"),
        segment("+5V", 30.00, 10.00, 28.00, 10.00, 0.50, "F.Cu"),
        segment("+5V", 28.00, 10.00, 28.00, 22.00, 0.50, "F.Cu"),
        segment("+5V", 28.00, 22.00, 34.19, 22.00, 0.50, "F.Cu"),
        # 3V3 pull-up for /OE, from ESP L22.
        segment("+3V3", 114.13, 54.70, 116.67, 54.70, 0.45),
        segment("+3V3", 114.13, 54.70, 114.13, 72.00, 0.45),
        segment("+3V3", 114.13, 72.00, 46.00, 72.00, 0.45),
        segment("+3V3", 46.00, 72.00, 46.00, 15.00, 0.45),
        segment("+3V3", 46.00, 15.00, 48.19, 15.00, 0.45),
        # GPIO18 to /1OE and pull-up node.
        segment("IR_EN", 91.27, 54.70, 91.27, 66.00, 0.35),
        segment("IR_EN", 91.27, 66.00, 55.81, 66.00, 0.35),
        segment("IR_EN", 55.81, 66.00, 55.81, 15.00, 0.35),
        segment("IR_EN", 55.81, 15.00, 55.81, 8.00, 0.35),
        segment("IR_EN", 55.81, 8.00, 30.00, 8.00, 0.35),
        segment("IR_EN", 30.00, 8.00, 30.00, 14.38, 0.35),
        segment("IR_EN", 30.00, 14.38, 34.19, 14.38, 0.35),
        # SDA divider.
        segment("SDA_AC", 10.00, 20.08, 12.50, 20.08, 0.35, "F.Cu"),
        segment("SDA_AC", 12.50, 20.08, 12.50, 33.00, 0.35, "F.Cu"),
        segment("SDA_AC", 12.50, 33.00, 16.19, 33.00, 0.35, "F.Cu"),
        segment("SDA_DIV", 23.81, 33.00, 23.81, 38.00, 0.35, "F.Cu"),
        segment("SDA_DIV", 23.81, 38.00, 24.19, 38.00, 0.35, "F.Cu"),
        segment("SDA_DIV", 23.81, 33.00, 23.81, 42.00, 0.35, "F.Cu"),
        segment("SDA_DIV", 23.81, 42.00, 96.35, 42.00, 0.35, "F.Cu"),
        segment("SDA_DIV", 96.35, 42.00, 96.35, 54.70, 0.35, "F.Cu"),
        # IRIN drive path.
        segment("IRIN_DRV", 34.19, 19.46, 31.00, 19.46, 0.35),
        segment("IRIN_DRV", 31.00, 19.46, 31.00, 22.00, 0.35),
        segment("IRIN_DRV", 31.00, 22.00, 25.81, 22.00, 0.35),
        segment("IRIN_AC", 18.19, 22.00, 18.19, 22.62, 0.35),
        segment("IRIN_AC", 18.19, 22.62, 10.00, 22.62, 0.35),
    ]

    net_lines = [f'  (net {idx} "{name}")' for name, idx in sorted(NETS.items(), key=lambda item: item[1])]
    lines_out = [
        '(kicad_pcb (version 20240108) (generator "python") (generator_version "1")',
        '  (general (thickness 1.6))',
        '  (paper "A4")',
        "  (layers",
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user)',
        '    (33 "F.Adhes" user)',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user)',
        '    (37 "F.SilkS" user)',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '    (45 "Margin" user)',
        '    (46 "B.CrtYd" user)',
        '    (47 "F.CrtYd" user)',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        "  )",
        "  (setup",
        "    (pad_to_mask_clearance 0)",
        "    (allow_soldermask_bridges_in_footprints no)",
        "    (pcbplotparams",
        "      (layerselection 0x00010fc_ffffffff)",
        "      (plot_on_all_layers_selection 0x0000000_00000000)",
        "      (disableapertmacros no)",
        "      (usegerberextensions no)",
        "      (usegerberattributes yes)",
        "      (usegerberadvancedattributes yes)",
        "      (creategerberjobfile yes)",
        "      (dashed_line_dash_ratio 12.000000)",
        "      (dashed_line_gap_ratio 3.000000)",
        "      (svguseinch no)",
        "      (svgprecision 6)",
        "      (excludeedgelayer true)",
        "      (plotframeref no)",
        "      (viasonmask no)",
        "      (mode 1)",
        "      (useauxorigin false)",
        "      (hpglpennumber 1)",
        "      (hpglpenspeed 20)",
        "      (hpglpendiameter 15.000000)",
        "      (pdf_front_fp_property_popups true)",
        "      (pdf_back_fp_property_popups true)",
        "      (dxfpolygonmode true)",
        "      (dxfimperialunits true)",
        "      (dxfusepcbnewfont true)",
        "      (psnegative false)",
        "      (psa4output false)",
        "      (plot_black_and_white false)",
        "      (plotinvisibletext false)",
        "      (sketchpadsonfab false)",
        "      (plotreference true)",
        "      (plotvalue true)",
        "      (plotpadnumbers false)",
        "      (hidednponfab false)",
        "      (sketchdnponfab true)",
        "      (crossoutdnponfab true)",
        "      (subtractmaskfromsilk false)",
        "      (outputformat 1)",
        "      (mirror false)",
        "      (drillshape 1)",
        "      (scaleselection 1)",
        "      (outputdirectory \"gerbers\")",
        "    )",
        "  )",
        *net_lines,
        '  (gr_rect (start 5.00 5.00) (end 125.00 75.00) (stroke (width 0.10) (type solid)) (fill none) (layer "Edge.Cuts") '
        f'(uuid "{kid("board-edge")}"))',
        gr_text("VALBERG EX-AC12-21 bridge v1", 65.0, 8.5, 1.2),
        gr_text("JP1 open before USB power", 34.0, 12.0, 0.8),
        gr_text("J1: RED +5V / BLUE GND / ORANGE SDA / YELLOW IRIN", 65.0, 70.5, 0.8),
        gr_text("ESP footprint assumes 2x22, 25.4mm row spacing. Verify before ordering.", 65.0, 73.0, 0.7),
        *footprints,
        *tracks,
        '  (zone (net 1) (net_name "GND") (layer "B.Cu") (uuid "' + kid("gnd-zone") + '")',
        "    (hatch edge 0.50)",
        "    (connect_pads (clearance 0.40))",
        "    (min_thickness 0.25) (filled_areas_thickness no)",
        "    (fill (thermal_gap 0.50) (thermal_bridge_width 0.50))",
        "    (polygon (pts (xy 6.00 6.00) (xy 124.00 6.00) (xy 124.00 74.00) (xy 6.00 74.00)))",
        "  )",
        ")",
    ]
    return "\n".join(lines_out) + "\n"


def make_schematic() -> str:
    notes = [
        "VALBERG EX-AC12-21 ESPHome bridge v1",
        "",
        "This schematic is intentionally compact. The routed PCB is authoritative for v1.",
        "",
        "J1 AC harness:",
        "  1 RED +5V -> JP1 pin 1 (AC_5V)",
        "  2 BLUE GND -> common GND",
        "  3 ORANGE SDA -> R1 10k -> SDA_DIV -> ESP GPIO16, R2 20k -> GND",
        "  4 YELLOW IRIN <- R4 1k <- U1 pin 3 1Y",
        "",
        "JP1 isolates AC +5V from board +5V. Open JP1 before USB flashing if AC harness is connected.",
        "",
        "U1 SN74AHCT125N:",
        "  pin 14 VCC -> +5V, pin 7 GND -> GND",
        "  pin 1 /1OE -> ESP GPIO18 and R3 10k pull-up to +3V3",
        "  pin 2 1A -> GND, pin 3 1Y -> R4 1k -> IRIN",
        "  unused /OE pins 4/10/13 -> +5V, unused A pins 5/9/12 -> GND, Y pins 6/8/11 NC",
        "",
        "ESP footprint assumes 2x22 pins, 2.54mm pitch, 25.4mm row spacing.",
        "Measure the real ESP module before ordering PCB.",
    ]
    rows = [
        '(kicad_sch (version 20240108) (generator "python") (generator_version "1")',
        f'  (uuid "{kid("schematic-root")}")',
        '  (paper "A4")',
        "  (lib_symbols)",
        '  (title_block',
        '    (title "VALBERG AC bridge v1")',
        '    (company "esphome-valberg-ac")',
        "  )",
    ]
    y = 20.0
    for i, note in enumerate(notes):
        size = 1.5 if i == 0 else 1.0
        rows.append(
            f'  (text "{note}" (at 20.00 {y:.2f} 0) {effects(size, "left")} (uuid "{kid(f"sch-note-{i}")}"))'
        )
        y += 5.0 if note == "" else 4.2
    rows.append(")")
    return "\n".join(rows) + "\n"


def make_project() -> str:
    data = {
        "meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1},
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.1,
                    "copper_line_width": 0.4,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "silk_line_width": 0.12,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.15,
                    "track_width": 0.45,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                }
            }
        },
        "net_settings": {
            "classes": [
                {
                    "name": "Default",
                    "clearance": 0.25,
                    "track_width": 0.35,
                    "via_diameter": 0.8,
                    "via_drill": 0.4,
                    "wire_width": 0.25,
                    "nets": ["SDA_AC", "SDA_DIV", "IRIN_AC", "IR_EN", "IRIN_DRV", "+3V3"],
                },
                {
                    "name": "Power",
                    "clearance": 0.30,
                    "track_width": 0.70,
                    "via_diameter": 1.0,
                    "via_drill": 0.5,
                    "wire_width": 0.35,
                    "nets": ["GND", "AC_5V", "+5V"],
                },
            ]
        },
        "libraries": {
            "pinned_footprint_libs": ["valberg_ac"],
            "pinned_symbol_libs": [],
        },
        "schematic": {},
        "sheets": [[kid("schematic-root"), ""]],
    }
    return json.dumps(data, indent=2) + "\n"


def make_fp_lib_table() -> str:
    return (
        "(fp_lib_table\n"
        '  (lib (name "valberg_ac")(type "KiCad")(uri "${KIPRJMOD}/valberg-ac-bridge.pretty")(options "")'
        '(descr "Local footprints for the VALBERG AC bridge"))\n'
        ")\n"
    )


def make_esp_mod() -> str:
    fp = esp_footprint("REF**", "ESP32-S3 DevKit", 0.0, 0.0, False)
    fp = fp.replace('  (footprint "valberg_ac:ESP32S3_DevKit_2x22_W25.4mm"', '(footprint "ESP32S3_DevKit_2x22_W25.4mm"')
    return fp + "\n"


def make_readme() -> str:
    return """# VALBERG AC bridge KiCad v1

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
"""


def make_bom() -> str:
    rows = [
        ["Reference", "Value", "Footprint", "Notes"],
        ["U2", "ESP32-S3 DevKit", "2x22 header, 25.4mm row spacing", "Verify against real module before ordering"],
        ["U1", "SN74AHCT125N", "DIP-14 W7.62mm", "AHCT buffer, through-hole"],
        ["J1", "AC harness", "1x4 2.54mm header", "Pin1 red +5V, pin2 blue GND, pin3 orange SDA, pin4 yellow IRIN"],
        ["JP1", "5V isolate", "1x2 2.54mm header + shunt", "Open before USB flashing if AC harness is connected"],
        ["R1", "10k", "DIN0207 axial 7.62mm", "SDA top divider resistor"],
        ["R2", "20k", "DIN0207 axial 7.62mm", "18k also safe; 22k acceptable with voltage check"],
        ["R3", "10k", "DIN0207 axial 7.62mm", "Pull-up /1OE to ESP 3V3"],
        ["R4", "1k", "DIN0207 axial 7.62mm", "Series resistor U1 1Y to IRIN"],
        ["C1", "100nF", "Ceramic disc P2.50mm", "U1 decoupling"],
        ["C2", "470uF or 1000uF, >=16V", "Radial electrolytic D10 P5", "Bulk cap near ESP; + to +5V, - to GND"],
        ["C3", "100nF", "Ceramic disc P2.50mm", "ESP local decoupling"],
    ]
    import io

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerows(rows)
    return buf.getvalue()


def assert_balanced_sexpr(path: Path, content: str) -> None:
    depth = 0
    in_string = False
    escape = False
    for index, char in enumerate(content):
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                raise ValueError(f"{path}: too many closing parentheses near byte {index}")
    if in_string:
        raise ValueError(f"{path}: unterminated string")
    if depth != 0:
        raise ValueError(f"{path}: unbalanced parentheses depth={depth}")


def write(path: Path, content: str) -> None:
    if path.suffix in {".kicad_pcb", ".kicad_sch", ".kicad_mod"}:
        assert_balanced_sexpr(path, content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(OUT_DIR)}")


def main() -> int:
    PRETTY_DIR.mkdir(parents=True, exist_ok=True)
    write(OUT_DIR / f"{PROJECT}.kicad_pro", make_project())
    write(OUT_DIR / f"{PROJECT}.kicad_pcb", make_pcb())
    write(OUT_DIR / f"{PROJECT}.kicad_sch", make_schematic())
    write(OUT_DIR / "fp-lib-table", make_fp_lib_table())
    write(PRETTY_DIR / "ESP32S3_DevKit_2x22_W25.4mm.kicad_mod", make_esp_mod())
    write(OUT_DIR / "README.md", make_readme())
    write(OUT_DIR / "bom.csv", make_bom())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
