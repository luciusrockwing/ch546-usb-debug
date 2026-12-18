from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .capture import TraceWriter
from .mcp_transport import MCPError, ToolCaller
from .session import USBInterfaceSession


def _payload_hex(result: Any) -> str | None:
    if isinstance(result, dict):
        for key in ("data_hex", "hex", "data"):
            value = result.get(key)
            if isinstance(value, str):
                return value
            if isinstance(value, list) and all(isinstance(item, int) for item in value):
                return bytes(value).hex()
    if isinstance(result, list) and all(isinstance(item, int) for item in result):
        return bytes(result).hex()
    return None


async def read_hid_report_descriptor(
    mcp: ToolCaller, device_id: str, interface_number: int = 0, length: int = 256
) -> dict[str, Any]:
    async with USBInterfaceSession(mcp, device_id, interface_number):
        result = await mcp.call_tool(
            "usb_control_read",
            {
                "device_id": device_id,
                "request_type": 0x81,
                "request": 0x06,
                "value": 0x2200,
                "index": interface_number,
                "length": length,
                "timeout": 1000,
            },
        )
    return {"device_id": device_id, "interface_number": interface_number, "result": result}


async def listen(
    mcp: ToolCaller,
    device_id: str,
    output: Path,
    duration_seconds: float,
    read_timeout_ms: int,
    endpoint: int = 0x82,
    interface_number: int = 0,
) -> dict[str, Any]:
    if duration_seconds <= 0:
        raise ValueError("Capture duration must be positive")
    if not 1 <= read_timeout_ms <= 360_000:
        raise ValueError("Read timeout must be between 1 and 360000 ms")

    counts = {"reports": 0, "timeouts": 0, "bytes": 0}
    started = time.monotonic()
    with TraceWriter(output) as trace:
        trace.write({
            "event": "capture_start", "device_id": device_id,
            "endpoint": f"0x{endpoint:02x}", "duration_seconds": duration_seconds,
            "read_timeout_ms": read_timeout_ms,
        })
        async with USBInterfaceSession(mcp, device_id, interface_number):
            trace.write({"event": "interface_claimed", "device_id": device_id})
            while True:
                remaining = duration_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    break
                call_started = time.monotonic()
                try:
                    result = await mcp.call_tool(
                        "usb_interrupt_read",
                        {
                            "device_id": device_id,
                            "endpoint": endpoint,
                            "length": 64,
                            "timeout": min(read_timeout_ms, max(1, int(remaining * 1000))),
                        },
                    )
                except MCPError as exc:
                    elapsed_ms = round((time.monotonic() - call_started) * 1000, 3)
                    if "timeout" not in str(exc).lower() and "timed out" not in str(exc).lower():
                        trace.write({"event": "error", "message": str(exc), "elapsed_ms": elapsed_ms})
                        raise
                    counts["timeouts"] += 1
                    trace.write({"event": "timeout", "elapsed_ms": elapsed_ms})
                    continue

                elapsed_ms = round((time.monotonic() - call_started) * 1000, 3)
                payload = _payload_hex(result)
                counts["reports"] += 1
                counts["bytes"] += len(payload) // 2 if payload else 0
                trace.write({
                    "event": "interrupt_in", "endpoint": f"0x{endpoint:02x}",
                    "elapsed_ms": elapsed_ms, "data_hex": payload, "raw_result": result,
                })
        trace.write({"event": "interface_released", "device_id": device_id})
        trace.write({"event": "capture_complete", **counts})
    return {**counts, "output": str(output), "elapsed_seconds": round(time.monotonic() - started, 3)}
