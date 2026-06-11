# Protocol Notes

These notes document the parts of the VALBERG EX-AC12-21 protocol that are used
by this ESPHome bridge.

Only this model has been tested. Similar Electra-style portable air conditioners
may share the same protocol, but compatibility must be confirmed on real
hardware.

## Signals

The bridge uses two low-voltage logic signals from the front-panel/control
board:

- `IRIN`: demodulated remote-control input. Commands are injected here.
- `SDA`: internal state feedback from the air conditioner. The ESP reads this
  passively through a resistor divider.

This project does not drive a 38 kHz IR LED. `IRIN` is already after the AC's IR
receiver/demodulator path, so the transmitted waveform is baseband pulse timing.

## IRIN Command Frames

The normal ESPHome `climate` entity sends 56-bit / 7-byte command frames on
`IRIN`.

Natural byte order:

```text
18 MM FS TT 00 00 CC
```

The component transmits these bytes MSB-first with no 38 kHz carrier.

Pulse timing:

| Part | Timing |
| --- | --- |
| Leader mark | `8800 us` |
| Leader space | `4400 us` |
| Bit mark | `500 us` |
| Bit 0 space | `600 us` |
| Bit 1 space | `1690 us` |
| Trailer mark | `500 us` |
| Final gap | about `25000 us` |

### `MM` byte

`MM` carries power, mode, and the "last button" command flag.

Known low-mode bits:

| Value | Meaning |
| --- | --- |
| `0x01` | Cool |
| `0x02` | Dry |
| `0x04` | Fan |

Known high bits:

| Bit | Meaning |
| --- | --- |
| `0x80` | Power on |
| `0x10` | Fan-speed command flag |
| `0x20` | Temperature command flag |

Observed examples:

| Meaning | `MM` |
| --- | --- |
| Cool on | `0x81` |
| Cool on, fan command | `0x91` |
| Cool on, temperature command | `0xA1` |
| Dry on | `0x82` |
| Fan on | `0x84` |
| Fan on, fan command | `0x94` |

The command flag appears to represent the last button/channel being changed.
The frame still carries a full command state, but the AC may use the flag when
deciding which field to apply.

### `FS` byte

`FS` carries fan speed and swing.

Known values:

| Value | Meaning |
| --- | --- |
| `0x01` | Fan speed 1 / low |
| `0x02` | Fan speed 2 / medium |
| `0x04` | Fan speed 3 / high |
| `0x20` | Vertical swing bit |

Dry mode forces `FS=0x01` when transmitting, because the AC does not expose
manual fan speed in Dry.

### `TT` byte

In Cool mode:

```text
TT = 0x10 + (target_celsius - 16)
```

Examples:

| Target | `TT` |
| --- | --- |
| 16 C | `0x10` |
| 17 C | `0x11` |
| 24 C | `0x18` |
| 31 C | `0x1F` |

Outside Cool mode, the firmware transmits `TT=0x10`.

### IR checksum

The IR checksum is the two's complement of the command bytes after the fixed
header:

```text
CC = (0x100 - ((MM + FS + TT) & 0xFF)) & 0xFF
```

Equivalently:

```text
(MM + FS + TT + CC) & 0xFF == 0
```

Example:

```text
18 94 02 10 00 00 5A
MM+FS+TT = 0x94 + 0x02 + 0x10 = 0xA6
CC       = 0x100 - 0xA6 = 0x5A
```

## SDA State Frames

`SDA` frames are captured as 9 bytes:

```text
09 AA BB AA BB MM SS TT CC
```

Captured byte order is LSB-first at the pulse decoder level. The tables below
use the captured byte values as they appear in ESPHome diagnostics and this
repository's notes.

Known structure:

| Byte | Meaning |
| --- | --- |
| `0` | Fixed header, usually `09` |
| `1..2` | Display/state value, often two 7-segment digit codes |
| `3..4` | Repeat of bytes `1..2` in stable state frames |
| `5` | State family / mode family |
| `6` | Status / cooling demand |
| `7` | `00` stable, `88` transition |
| `8` | Checksum |

The AC does not always send a complete snapshot in every frame. It alternates
between channels such as setpoint, fan speed, and off/ambient display. The
firmware keeps the last known state in memory and updates only the fields
carried by each decoded frame.

### Seven-segment digit codes

Temperature and display values are encoded as two seven-segment digit bytes.

| Digit | Byte |
| --- | --- |
| 0 | `FC` |
| 1 | `60` |
| 2 | `DA` |
| 3 | `F2` |
| 4 | `66` |
| 5 | `B6` |
| 6 | `BE` |
| 7 | `E0` |
| 8 | `FE` |
| 9 | `F6` |

Examples:

| Value | `AA BB` |
| --- | --- |
| 15 | `60 B6` |
| 16 | `60 BE` |
| 20 | `DA FC` |
| 24 | `DA 66` |
| 31 | `F2 60` |

The same display code can represent different data depending on `MM/SS`:

- `MM=80`, `SS=10/14`: Cool target setpoint.
- `MM=00`, `SS=14`: Off display / AC internal ambient display.

The off-mode ambient/display value is not a good room-temperature sensor for
thermostat regulation. Use a separate room sensor in Home Assistant.

### Fan feedback codes

Known fan value codes:

| `AA BB` | Meaning |
| --- | --- |
| `8E 60` | Fan speed 1 |
| `8E DA` | Fan speed 2 |
| `8E F2` | Fan speed 3 |
| `8E EE` | Fan-mode marker, not a reliable speed |

Fan codes appear in at least two families:

| `MM` | `SS` | Meaning |
| --- | --- | --- |
| `20` | `00` | Fan mode |
| `80` | `00` or `04` | Cool-mode fan-speed channel |

### Mode and status families

Known `MM` values:

| `MM` | Meaning |
| --- | --- |
| `00` | Off, display/ambient value |
| `20` | Fan mode |
| `40` | Dry mode |
| `80` | Cool mode or Cool fan-speed channel |

Known `SS` values:

| `SS` | Working meaning |
| --- | --- |
| `00` | No active cooling demand / fan-only state |
| `04` | Active cooling or dry demand on some channels |
| `10` | Cool setpoint, cooling demand inactive |
| `14` | Cool setpoint with cooling demand active, or Off display |

Known stable examples:

| Meaning | SDA frame |
| --- | --- |
| Off, display 15 C | `09 60 B6 60 B6 00 14 00 1F` |
| Fan speed 1 | `09 8E 60 8E 60 80 00 00 9B` |
| Fan speed 2 | `09 8E DA 8E DA 80 00 00 C1` |
| Fan speed 3 | `09 8E F2 8E F2 80 00 00 D6` |
| Cool 16 C, demand active | `09 60 BE 60 BE 80 14 00 98` |
| Cool 16 C, demand inactive | `09 60 BE 60 BE 80 10 00 9F` |
| Dry mode | `09 7A 2E 7A 2E 40 04 00 0D` |
| Fan mode marker | `09 8E EE 8E EE 20 00 00 7D` |

### SDA checksum

The firmware verifies the SDA checksum by bit-reversing bytes into natural
order, summing bytes `0..7`, adding `0x5A`, and comparing with the natural
checksum byte:

```text
natural(CC) == (sum(natural bytes 0..7) + 0x5A) & 0xFF
```

Corrupted frames are ignored.

## Timing And Control Policy

The AC accepts one valid command frame per action. Repeating frames too closely
can create double beeps or ignored commands, so the component:

- spaces climate transmissions by at least about `1 s`;
- suppresses exact duplicate command frames for about `12 s`;
- keeps the optimistic Home Assistant command state briefly so old SDA feedback
  cannot immediately roll the UI back while the AC is still resyncing.

SDA remains the source of real state after that short command-hold window.

