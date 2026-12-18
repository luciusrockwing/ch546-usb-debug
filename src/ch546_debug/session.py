from __future__ import annotations

from types import TracebackType
from typing import Any

from .mcp_transport import MCPError, ToolCaller


class USBInterfaceSession:
    """The sole owner of interface claim and kernel-driver restoration."""

    def __init__(self, mcp: ToolCaller, device_id: str, interface_number: int = 0) -> None:
        self.mcp = mcp
        self.device_id = device_id
        self.interface_number = interface_number
        self.driver_was_active: bool | None = None
        self.claimed = False

    async def __aenter__(self) -> USBInterfaceSession:
        state = await self.mcp.call_tool(
            "check_kernel_driver",
            {"device_id": self.device_id, "interface_number": self.interface_number},
        )
        if not isinstance(state, dict) or "kernel_driver_active" not in state:
            raise MCPError("Could not determine kernel driver state")
        self.driver_was_active = bool(state["kernel_driver_active"])
        await self.mcp.call_tool(
            "claim_interface",
            {
                "device_id": self.device_id,
                "interface_number": self.interface_number,
                "detach_kernel": True,
            },
        )
        self.claimed = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if not self.claimed:
            return
        try:
            await self.mcp.call_tool(
                "release_interface",
                {
                    "device_id": self.device_id,
                    "interface_number": self.interface_number,
                    "reattach_kernel": bool(self.driver_was_active),
                },
            )
        finally:
            self.claimed = False
