from __future__ import annotations

from collections import defaultdict
from typing import Any

import pytest

from ch546_debug.mcp_transport import MCPError


class FakeMCP:
    def __init__(self) -> None:
        self.responses: dict[str, list[Any]] = defaultdict(list)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def queue(self, name: str, *responses: Any) -> None:
        self.responses[name].extend(responses)

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        self.calls.append((name, arguments))
        if not self.responses[name]:
            raise AssertionError(f"Unexpected tool call: {name} {arguments}")
        response = self.responses[name].pop(0)
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def fake_mcp() -> FakeMCP:
    return FakeMCP()


__all__ = ["FakeMCP", "MCPError", "fake_mcp"]
