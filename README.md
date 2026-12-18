# CH546 USB HID Debugger over MCP

Read-only Python workbench for inspecting and debugging a **WCH CH546 USB HID device** through a remote **Model Context Protocol (MCP)** server. It discovers the device, reads USB and HID descriptors, manages interface ownership safely, and records interrupt-IN reports as timestamped JSONL.

The project is designed for protocol investigation: **observe first, preserve raw evidence, and never send arbitrary USB commands**.

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/Protocol-MCP-6B4EFF)
![USB HID](https://img.shields.io/badge/USB-HID-2E8B57)
![Read only](https://img.shields.io/badge/USB%20writes-disabled-important)

## Why this project exists

The CH546 is an 8-bit USB microcontroller, but the chip datasheet does not define the application protocol used by every CH546 firmware image. This tool starts with the actual device instead of assumptions:

1. Find the device by VID/PID, even when its bus address changes.
2. Record its USB configuration and endpoints.
3. Read and preserve the HID report descriptor.
4. Capture raw interrupt-IN traffic with bounded timeouts.
5. Restore the interface and kernel driver after success or failure.

There is deliberately **no USB write command** in the current release.

## Features

- MCP-first remote USB access using the official Python MCP client.
- VID/PID discovery with ambiguous-device protection.
- USB identity, configuration, interface, endpoint, and driver inspection.
- Standard HID report-descriptor acquisition through MCP.
- Exception-safe interface claim, release, and kernel-driver reattachment.
- Interrupt-IN capture to flush-on-write JSONL files.
- FastMCP `structuredContent.result` envelope compatibility.
- Existing traces are never overwritten.
- Fake-MCP unit tests that require no USB hardware.
- No PyUSB or HIDAPI dependency on the client.

## CH546 USB profile

The following values were observed live from a WCH CH546, not inferred from the chip name.

| Property | Observed value |
|---|---|
| Vendor ID | `0x0416` |
| Product ID | `0x5020` |
| Manufacturer | `wch.cn` |
| Product | `CH546` |
| Example bus address | `1:19` — temporary; rediscover after reconnecting |
| USB version | `1.10` |
| Speed | Full-speed USB, 12 Mbps |
| Device max packet size | 64 bytes |
| Configurations | 1 |
| Active configuration value | 1 |
| Interfaces | 1 |
| Interface | 0, alternate setting 0 |
| Interface class | Human Interface Device (HID) |
| Interface subclass/protocol | No subclass, protocol `0x00` |
| Power | Bus-powered, 70 mA maximum |
| Remote wakeup | Supported |
| Serial number | None |
| Initial driver state | Kernel driver attached |

### Endpoints

| Endpoint | Direction | Transfer type | Max packet | Interval |
|---|---|---|---:|---:|
| `0x82` | Device to host (`IN`) | Interrupt | 64 bytes | 1 ms |
| `0x02` | Host to device (`OUT`) | Interrupt | 64 bytes | 1 ms |

The current implementation reads only from `0x82`. It does not write to `0x02`.

## HID report descriptor

The live MCP probe returned this 34-byte descriptor:

```text
06 00 ff 09 01 a1 01 09 02 15 00 26 00 ff 75 08
95 40 81 06 09 02 15 00 26 00 ff 75 08 95 40 91 06 c0
```

Continuous hex:

```text
0600ff0901a101090215002600ff750895408106090215002600ff750895409106c0
```

Decoded structure:

| Bytes | Meaning |
|---|---|
| `06 00 ff` | Vendor-defined usage page `0xff00` |
| `09 01` | Usage `1` |
| `a1 01` | Application Collection |
| `09 02` | Usage `2` |
| `15 00` | Logical Minimum `0` |
| `26 00 ff` | Logical Maximum `0xff00` (`65280`) |
| `75 08` | Report Size: 8 bits |
| `95 40` | Report Count: 64 |
| `81 06` | Input: Data, Variable, Relative |
| `09 02` | Usage `2` |
| `15 00` | Logical Minimum `0` |
| `26 00 ff` | Logical Maximum `0xff00` (`65280`) |
| `75 08` | Report Size: 8 bits |
| `95 40` | Report Count: 64 |
| `91 06` | Output: Data, Variable, Relative |
| `c0` | End Collection |

Important details:

- Reports use a **vendor-defined** application collection.
- Input and Output reports are each **64 bytes**.
- There is **no Report ID item**, so reports are unnumbered.
- The encoded Logical Maximum is `0xff00`, not `0x00ff`; the tool preserves the observed value rather than silently correcting it.
- Descriptor validity does not reveal command semantics and does not justify sending arbitrary payloads.

See [docs/protocol.md](docs/protocol.md) for observed evidence, inference boundaries, and the next proposed experiment.

## Architecture

```text
ch546-debug CLI
    |
    v
MCPTransport ------> Remote MCP server ------> mcusb ------> CH546
    |
    +--> Device discovery and inspection
    +--> USBInterfaceSession ownership lifecycle
    +--> HID descriptor probe
    +--> Interrupt-IN capture
    |
    v
Timestamped JSONL traces
```

State ownership is deliberately narrow:

- `MCPTransport` owns the network session and response decoding.
- `USBInterfaceSession` is the sole owner of interface claim/release and driver restoration.
- `TraceWriter` owns JSONL creation and flushing.
- The CLI contains no direct USB implementation.

## Requirements

- Python 3.10 or later.
- Network access to an MCP server exposing the relevant USB tools.
- A CH546-compatible HID device for live hardware operations.
- Permission to claim the USB interface on the MCP host.

Expected MCP operations include:

```text
list_usb_devices
identify_device
inspect_device
check_kernel_driver
claim_interface
release_interface
usb_control_read
usb_interrupt_read
```

## Installation

Check dependency compatibility with the target machine before installation.

```sh
git clone https://github.com/luciusrockwing/ch546-usb-debug.git
cd ch546-usb-debug
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
```

For a runtime-only installation:

```sh
python -m pip install -e .
```

## Configuration

The default MCP endpoint is:

```text
http://100.111.85.65:8766/mcp
```

Override it per command:

```sh
ch546-debug --mcp-url http://HOST:PORT/mcp doctor
```

Or through the environment:

```sh
export CH546_MCP_URL=http://HOST:PORT/mcp
```

The endpoint should remain on a trusted network. Do not expose an unauthenticated USB-control MCP server to the public internet.

## Quick start

### 1. Inspect without changing driver ownership

```sh
ch546-debug doctor
```

The command resolves one unique `0416:5020` device and prints its identity, descriptors, endpoints, and interface-0 driver state.

Select an address explicitly if multiple identical devices are present:

```sh
ch546-debug --device-id 1:19 doctor
```

### 2. Read the HID report descriptor

```sh
ch546-debug descriptor --allow-detach \
  --out traces/report-descriptor.json
```

This may temporarily detach the kernel driver. Cleanup releases the interface and reattaches the previously active driver.

### 3. Capture interrupt-IN traffic

```sh
ch546-debug listen --allow-detach \
  --seconds 10 \
  --read-timeout-ms 250 \
  --out traces/idle.jsonl
```

The output path must be new. Run the capture while performing one documented physical action on the device to distinguish idle behavior from event-driven reports.

### JSONL event example

```json
{"captured_at":"2026-12-17T22:29:12.805308+00:00","elapsed_ms":427.487,"event":"timeout"}
```

Interrupt records can include `endpoint`, `elapsed_ms`, `data_hex`, and the unmodified `raw_result`. A timeout means no report arrived within that read's bounded wait; it does not automatically indicate a broken device.

## Safety model

- USB Output writes are not implemented.
- `--allow-detach` is mandatory for descriptor and capture operations.
- Driver state is checked before claiming the interface.
- Cleanup runs on success and exception paths.
- A previously active kernel driver is reattached; an inactive one is not activated.
- Existing trace files are never replaced.
- Arbitrary vendor-request scanning and payload fuzzing are outside the default workflow.

## Verified hardware results

Live verification against the CH546 and remote MCP server confirmed:

- Successful Python MCP discovery and inspection.
- Successful 34-byte HID report-descriptor acquisition.
- Ten-second idle capture: 26 bounded reads, zero Input reports, zero payload bytes.
- Normal interface release after the capture.
- Kernel driver restored after descriptor and capture operations.
- Zero USB Output packets sent.

The idle result suggests the device was silent during that window. It does not distinguish between physical-event-driven and command-driven firmware.

## Tests

```sh
pytest
```

Current result: **18 tests passed**.

The suite covers:

- Hexadecimal VID/PID parsing and unique-device resolution.
- Doctor data collection.
- MCP structured, text, and FastMCP-envelope decoding.
- Exact HID descriptor request parameters.
- Interface cleanup after success, claim failure, and probe failure.
- Report and timeout recording.
- Invalid JSONL handling and overwrite protection.

Unit tests use a fake MCP transport and require no USB device. Live hardware verification is a separate operation.

## Troubleshooting

### `No USB device matches 0416:5020`

Reconnect the device and run `doctor` again. Bus addresses can change; avoid treating `1:19` as permanent.

### `Multiple USB devices match`

Pass the intended `--device-id BUS:ADDRESS` explicitly.

### `Resource busy`

A kernel driver may own interface 0. Descriptor and capture commands handle ownership only when `--allow-detach` is present. Verify driver restoration afterward if another client interrupted the session.

### Reads repeatedly time out

The device may be idle. Capture during a known physical action. Do not treat a bounded read timeout as proof of firmware failure.

### Output file already exists

Choose a new trace filename. Existing evidence is intentionally protected from replacement.

## Project structure

```text
src/ch546_debug/
├── cli.py              # argparse CLI
├── mcp_transport.py    # MCP connection and result decoding
├── device.py           # Discovery and inspection
├── session.py          # Claim/release/driver lifecycle
├── probe.py            # Descriptor and interrupt-IN probes
└── capture.py          # JSONL writer and reader
tests/                  # Fake-MCP unit tests
docs/protocol.md        # Observed USB/HID evidence and inference limits
```

## Support the project

If this tool saves you debugging time, you can leave a tip on Ko-fi:

**[☕ Support luciusrockwing on Ko-fi](https://ko-fi.com/luciusrockwing)**

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Tip%20luciusrockwing-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/luciusrockwing)

---

Last reviewed: **2026-12-18**.
