from __future__ import annotations

import json
from pathlib import Path

import pytest

from ch546_debug.capture import read_trace
from ch546_debug.mcp_transport import MCPError
from ch546_debug.probe import listen, read_hid_report_descriptor
from conftest import FakeMCP


def claim_responses(fake_mcp: FakeMCP) -> None:
    fake_mcp.queue("check_kernel_driver", {"kernel_driver_active": True})
    fake_mcp.queue("claim_interface", {"claimed": True})
    fake_mcp.queue("release_interface", {"released": True})


@pytest.mark.asyncio
async def test_descriptor_uses_standard_hid_request_and_cleans_up(fake_mcp: FakeMCP) -> None:
    claim_responses(fake_mcp)
    fake_mcp.responses["usb_control_read"].append({"data_hex": "05010902"})
    result = await read_hid_report_descriptor(fake_mcp, "1:19")
    assert result["result"]["data_hex"] == "05010902"
    call = next(args for name, args in fake_mcp.calls if name == "usb_control_read")
    assert call == {
        "device_id": "1:19", "request_type": 0x81, "request": 6,
        "value": 0x2200, "index": 0, "length": 256, "timeout": 1000,
    }
    assert fake_mcp.calls[-1][0] == "release_interface"


@pytest.mark.asyncio
async def test_listen_records_reports_and_timeouts(fake_mcp: FakeMCP, tmp_path: Path) -> None:
    claim_responses(fake_mcp)
    fake_mcp.queue(
        "usb_interrupt_read",
        {"data_hex": "010203"},
        MCPError("Transfer timed out"),
        MCPError("stop capture"),
    )
    output = tmp_path / "capture.jsonl"
    with pytest.raises(MCPError, match="stop capture"):
        await listen(fake_mcp, "1:19", output, 10, 250)
    events = read_trace(output)
    assert events[0]["event"] == "capture_start"
    assert events[2]["event"] == "interrupt_in"
    assert events[2]["data_hex"] == "010203"
    assert events[3]["event"] == "timeout"
    assert events[4]["event"] == "error"
    assert fake_mcp.calls[-1][0] == "release_interface"


@pytest.mark.asyncio
async def test_capture_does_not_overwrite(fake_mcp: FakeMCP, tmp_path: Path) -> None:
    output = tmp_path / "existing.jsonl"
    output.write_text("keep me", encoding="utf-8")
    with pytest.raises(FileExistsError):
        await listen(fake_mcp, "1:19", output, 1, 250)
    assert output.read_text(encoding="utf-8") == "keep me"
    assert fake_mcp.calls == []


def test_trace_rejects_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "bad.jsonl"
    path.write_text("not-json\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        read_trace(path)


def test_trace_output_is_jsonl(fake_mcp: FakeMCP, tmp_path: Path) -> None:
    from ch546_debug.capture import TraceWriter
    path = tmp_path / "trace.jsonl"
    with TraceWriter(path) as writer:
        writer.write({"event": "test", "value": 1})
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["event"] == "test"
    assert "captured_at" in record
