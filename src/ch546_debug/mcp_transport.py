from __future__ import annotations

import json
from contextlib import AsyncExitStack
from typing import Any, Protocol

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


class MCPError(RuntimeError):
    """An MCP transport or tool execution failure."""


class ToolCaller(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        """Invoke an MCP tool and return its decoded structured result."""


def decode_tool_result(result: Any) -> Any:
    if getattr(result, "isError", False):
        raise MCPError(extract_text(result) or "MCP tool execution failed")

    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict) and set(structured) == {"result"}:
        # FastMCP's wrap_result envelope may put serialized JSON in result.
        return parse_json_or_text(structured["result"])
    if structured is not None:
        return structured

    return parse_json_or_text(extract_text(result))


def parse_json_or_text(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    if not value:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def extract_text(result: Any) -> str:
    parts: list[str] = []
    for item in getattr(result, "content", []) or []:
        text = getattr(item, "text", None)
        if text is not None:
            parts.append(text)
    return "\n".join(parts)


class MCPTransport:
    """Own the network session; callers see only decoded tool results."""

    def __init__(self, url: str) -> None:
        self.url = url
        self._stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None

    async def __aenter__(self) -> MCPTransport:
        self._stack = AsyncExitStack()
        try:
            streams = await self._stack.enter_async_context(
                streamablehttp_client(self.url)
            )
            session = await self._stack.enter_async_context(
                ClientSession(streams[0], streams[1])
            )
            await session.initialize()
            self._session = session
            return self
        except Exception:
            await self._stack.aclose()
            self._stack = None
            raise

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._stack is not None:
            await self._stack.aclose()
        self._session = None
        self._stack = None

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        if self._session is None:
            raise MCPError("MCP transport is not connected")
        try:
            result = await self._session.call_tool(name, arguments)
        except Exception as exc:
            raise MCPError(f"MCP call {name} failed: {exc}") from exc
        return decode_tool_result(result)
