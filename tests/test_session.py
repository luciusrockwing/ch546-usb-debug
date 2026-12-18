from __future__ import annotations

import pytest

from ch546_debug.mcp_transport import MCPError
from ch546_debug.session import USBInterfaceSession
from conftest import FakeMCP


@pytest.mark.asyncio
async def test_session_releases_and_reattaches_on_exception(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("check_kernel_driver", {"kernel_driver_active": True})
    fake_mcp.queue("claim_interface", {"claimed": True})
    fake_mcp.queue("release_interface", {"released": True})
    with pytest.raises(RuntimeError, match="probe failed"):
        async with USBInterfaceSession(fake_mcp, "1:19"):
            raise RuntimeError("probe failed")
    release = fake_mcp.calls[-1]
    assert release[0] == "release_interface"
    assert release[1]["reattach_kernel"] is True


@pytest.mark.asyncio
async def test_session_does_not_reattach_previously_inactive_driver(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("check_kernel_driver", {"kernel_driver_active": False})
    fake_mcp.queue("claim_interface", {"claimed": True})
    fake_mcp.queue("release_interface", {"released": True})
    async with USBInterfaceSession(fake_mcp, "1:19"):
        pass
    assert fake_mcp.calls[-1][1]["reattach_kernel"] is False


@pytest.mark.asyncio
async def test_failed_claim_does_not_release(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("check_kernel_driver", {"kernel_driver_active": True})
    fake_mcp.queue("claim_interface", MCPError("busy"))
    with pytest.raises(MCPError, match="busy"):
        async with USBInterfaceSession(fake_mcp, "1:19"):
            pass
    assert [name for name, _ in fake_mcp.calls] == ["check_kernel_driver", "claim_interface"]
