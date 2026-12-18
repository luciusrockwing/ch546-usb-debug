from __future__ import annotations

from types import SimpleNamespace

import pytest

from ch546_debug.mcp_transport import MCPError, decode_tool_result


def test_decode_structured_content() -> None:
    result = SimpleNamespace(isError=False, structuredContent={"ok": True}, content=[])
    assert decode_tool_result(result) == {"ok": True}


def test_decode_json_text() -> None:
    content = [SimpleNamespace(text='{"device_id":"1:19"}')]
    result = SimpleNamespace(isError=False, structuredContent=None, content=content)
    assert decode_tool_result(result) == {"device_id": "1:19"}


def test_decode_plain_text() -> None:
    result = SimpleNamespace(
        isError=False, structuredContent=None, content=[SimpleNamespace(text="ok")]
    )
    assert decode_tool_result(result) == "ok"


def test_decode_fastmcp_wrapped_json_result() -> None:
    result = SimpleNamespace(
        isError=False,
        structuredContent={"result": '[{"device_id":"1:19"}]'},
        content=[SimpleNamespace(text='[{"device_id":"1:19"}]')],
    )
    assert decode_tool_result(result) == [{"device_id": "1:19"}]


def test_decode_tool_error() -> None:
    result = SimpleNamespace(
        isError=True, structuredContent=None, content=[SimpleNamespace(text="busy")]
    )
    with pytest.raises(MCPError, match="busy"):
        decode_tool_result(result)
