"""Traces on disk, one JSON object per line."""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from pathlib import Path

from deopt.contracts import Decision, ToolCall, Trace, Usage


def append_trace(path: Path, trace: Trace) -> None:
    line = json.dumps(asdict(trace), ensure_ascii=False) + "\n"
    with open(path, "ab") as file:
        file.write(line.encode())
        file.flush()
        os.fsync(file.fileno())


def read_traces(path: Path) -> list[Trace]:
    """Read every complete line. A last line without a line break is an interrupted write."""
    complete, _, _ = path.read_bytes().rpartition(b"\n")
    return [_decode(line) for line in complete.split(b"\n") if line]


def drop_partial_line(path: Path) -> None:
    """Remove an interrupted write, which the next append would otherwise extend."""
    data = path.read_bytes()
    os.truncate(path, data.rfind(b"\n") + 1)


def _decode(line: bytes) -> Trace:
    data = json.loads(line)
    return Trace(
        case_id=data["case_id"],
        calls=tuple(ToolCall(**call) for call in data["calls"]),
        decision=Decision(**data["decision"]) if data["decision"] else None,
        usage=Usage(**data["usage"]),
        model=data["model"],
    )
