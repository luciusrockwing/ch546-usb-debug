from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any, Sequence

from .device import doctor, parse_usb_id, resolve_device
from .mcp_transport import MCPError, MCPTransport
from .probe import listen, read_hid_report_descriptor

DEFAULT_URL = "http://100.111.85.65:8766/mcp"


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Read-only CH546 USB/HID debugging over MCP")
    root.add_argument("--mcp-url", default=os.getenv("CH546_MCP_URL", DEFAULT_URL))
    root.add_argument("--vid", default="0416", help="Vendor ID in hexadecimal")
    root.add_argument("--pid", default="5020", help="Product ID in hexadecimal")
    root.add_argument("--device-id", help="Explicit bus:address; otherwise resolve a unique VID/PID match")
    commands = root.add_subparsers(dest="command", required=True)

    commands.add_parser("doctor", help="Inspect identity, descriptors, endpoints, and driver state")

    descriptor = commands.add_parser("descriptor", help="Read the HID report descriptor")
    descriptor.add_argument("--allow-detach", action="store_true", required=True)
    descriptor.add_argument("--out", type=Path, help="Optional JSON output path; must not already exist")

    capture = commands.add_parser("listen", help="Capture interrupt IN reports without sending data")
    capture.add_argument("--allow-detach", action="store_true", required=True)
    capture.add_argument("--seconds", type=float, default=10.0)
    capture.add_argument("--read-timeout-ms", type=int, default=250)
    capture.add_argument("--out", type=Path, required=True)
    return root


async def run(args: argparse.Namespace) -> dict[str, Any]:
    vendor_id = parse_usb_id(args.vid)
    product_id = parse_usb_id(args.pid)
    async with MCPTransport(args.mcp_url) as mcp:
        device_id = await resolve_device(mcp, vendor_id, product_id, args.device_id)
        if args.command == "doctor":
            return await doctor(mcp, device_id)
        if args.command == "descriptor":
            result = await read_hid_report_descriptor(mcp, device_id)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                with args.out.open("x", encoding="utf-8") as output:
                    json.dump(result, output, indent=2, sort_keys=True)
                    output.write("\n")
            return result
        if args.command == "listen":
            return await listen(
                mcp, device_id, args.out, args.seconds, args.read_timeout_ms
            )
    raise AssertionError("Unreachable command")


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = asyncio.run(run(args))
    except (MCPError, ValueError, FileExistsError) as exc:
        print(json.dumps({"error": str(exc)}, sort_keys=True))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
