from __future__ import annotations

from typing import Any

from .mcp_transport import MCPError, ToolCaller


def parse_usb_id(value: str) -> int:
    try:
        number = int(value, 16)
    except ValueError as exc:
        raise ValueError(f"Invalid hexadecimal USB ID: {value}") from exc
    if not 0 <= number <= 0xFFFF:
        raise ValueError(f"USB ID must be between 0000 and ffff: {value}")
    return number


def _items(result: Any) -> list[dict[str, Any]]:
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        for key in ("devices", "items", "result"):
            if isinstance(result.get(key), list):
                return result[key]
    raise MCPError("Could not decode USB device list from MCP result")


async def resolve_device(
    mcp: ToolCaller, vendor_id: int, product_id: int, device_id: str | None = None
) -> str:
    if device_id is not None:
        return device_id
    result = await mcp.call_tool(
        "list_usb_devices", {"vendor_id": vendor_id, "product_id": product_id}
    )
    matches = _items(result)
    if not matches:
        raise MCPError(f"No USB device matches {vendor_id:04x}:{product_id:04x}")
    if len(matches) != 1:
        addresses = ", ".join(str(item.get("device_id", "?")) for item in matches)
        raise MCPError(f"Multiple USB devices match; select one explicitly: {addresses}")
    selected = matches[0].get("device_id")
    if not isinstance(selected, str) or not selected:
        raise MCPError("Matched USB device has no device_id")
    return selected


async def doctor(mcp: ToolCaller, device_id: str) -> dict[str, Any]:
    identity = await mcp.call_tool("identify_device", {"device_id": device_id})
    descriptor = await mcp.call_tool(
        "inspect_device", {"device_id": device_id, "include_endpoints": True}
    )
    driver = await mcp.call_tool(
        "check_kernel_driver", {"device_id": device_id, "interface_number": 0}
    )
    return {"device_id": device_id, "identity": identity, "descriptor": descriptor, "driver": driver}
