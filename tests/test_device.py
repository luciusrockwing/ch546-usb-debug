from __future__ import annotations

import pytest

from ch546_debug.device import doctor, parse_usb_id, resolve_device
from ch546_debug.mcp_transport import MCPError
from conftest import FakeMCP


def test_parse_usb_id() -> None:
    assert parse_usb_id("0416") == 0x0416
    assert parse_usb_id("5020") == 0x5020
    with pytest.raises(ValueError):
        parse_usb_id("not-hex")
    with pytest.raises(ValueError):
        parse_usb_id("10000")


@pytest.mark.asyncio
async def test_resolve_unique_device(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("list_usb_devices", [{"device_id": "1:19"}])
    assert await resolve_device(fake_mcp, 0x0416, 0x5020) == "1:19"
    assert fake_mcp.calls[0][1] == {"vendor_id": 0x0416, "product_id": 0x5020}


@pytest.mark.asyncio
async def test_resolve_rejects_missing_and_ambiguous(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("list_usb_devices", [])
    with pytest.raises(MCPError, match="No USB device"):
        await resolve_device(fake_mcp, 0x0416, 0x5020)
    fake_mcp.queue("list_usb_devices", [{"device_id": "1:19"}, {"device_id": "1:20"}])
    with pytest.raises(MCPError, match="Multiple USB devices"):
        await resolve_device(fake_mcp, 0x0416, 0x5020)


@pytest.mark.asyncio
async def test_explicit_device_skips_discovery(fake_mcp: FakeMCP) -> None:
    assert await resolve_device(fake_mcp, 0x0416, 0x5020, "1:19") == "1:19"
    assert fake_mcp.calls == []


@pytest.mark.asyncio
async def test_doctor_collects_ground_truth(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("identify_device", {"vid_pid": "0416:5020"})
    fake_mcp.queue("inspect_device", {"num_configurations": 1})
    fake_mcp.queue("check_kernel_driver", {"kernel_driver_active": True})
    result = await doctor(fake_mcp, "1:19")
    assert result["device_id"] == "1:19"
    assert result["driver"]["kernel_driver_active"] is True
    assert [name for name, _ in fake_mcp.calls] == [
        "identify_device", "inspect_device", "check_kernel_driver"
    ]
