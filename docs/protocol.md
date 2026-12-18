# CH546 protocol evidence

## Observed

Live MCP inspection on 2026-12-18 (+07):

- VID:PID `0416:5020`, device `1:19` during these probes.
- Full-speed USB; interface 0 is HID with no subclass.
- Interrupt IN `0x82` and interrupt OUT `0x02`, both with a 64-byte maximum packet and 1 ms interval.
- No serial number; the bus address must be rediscovered after reconnection.
- The kernel driver was active before and after both descriptor and capture probes.

Raw 34-byte HID report descriptor, obtained using MCP `usb_control_read`:

```text
06 00 ff 09 01 a1 01 09 02 15 00 26 00 ff 75 08
95 40 81 06 09 02 15 00 26 00 ff 75 08 95 40 91 06 c0
```

Hex without spaces:

```text
0600ff0901a101090215002600ff750895408106090215002600ff750895409106c0
```

Decoded items:

| Bytes | Item |
|---|---|
| `06 00 ff` | Usage Page: vendor-defined `0xff00` |
| `09 01` | Usage `1` |
| `a1 01` | Application Collection |
| `09 02` | Usage `2` |
| `15 00` | Logical Minimum `0` |
| `26 00 ff` | Logical Maximum `0xff00` (`65280`) |
| `75 08` | Report Size `8` bits |
| `95 40` | Report Count `64` |
| `81 06` | Input: Data, Variable, Relative |
| `09 02` | Usage `2` |
| `15 00` | Logical Minimum `0` |
| `26 00 ff` | Logical Maximum `0xff00` (`65280`) |
| `75 08` | Report Size `8` bits |
| `95 40` | Report Count `64` |
| `91 06` | Output: Data, Variable, Relative |
| `c0` | End Collection |

There is no Report ID item. Both Input and Output reports are therefore
64-byte unnumbered vendor-defined reports. The encoded Logical Maximum is
`0xff00`, not `0x00ff`; preserve that observed value rather than silently
correcting it.

A 10-second `listen` run using 250 ms per-read timeouts produced 26 reads,
zero Input reports, zero payload bytes, and normal interface cleanup. No
Output data was sent.

Artifacts:

- `traces/doctor.json`
- `traces/report-descriptor.json`
- `traces/idle.jsonl`

## Inferred

- The firmware is probably silent until a physical action occurs or a valid
  vendor-defined command is received. The idle capture alone cannot distinguish
  these possibilities.
- A timeout during this capture means no Input report arrived within the
  bounded read; it does not indicate that the endpoint or device is broken.
- Future Output experiments should use exactly 64 bytes and no Report ID
  prefix, but no command semantics are known yet. Descriptor validity alone
  does not justify sending an arbitrary payload.

## Next experiment

Capture `0x82` while the user performs one documented physical action on the
device. If the device is command-driven and has no physical action to perform,
obtain a known-good host exchange or firmware source before attempting Output.
Do not infer command bytes from the CH546 silicon datasheet.
