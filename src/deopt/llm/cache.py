"""Replies on disk, one JSON file per request fingerprint. Requests themselves are not stored."""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from deopt.contracts import Usage
from deopt.llm.chat import Message, Reply, ToolRequest


class ReplyCache:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def lock(self, key: str) -> Iterator[None]:
        """Make identical requests wait for each other, so that only the first one is paid.

        One lock file per key prefix keeps the folder small. The system frees it after a crash.
        """
        with open(self.folder / f"{key[:2]}.lock", "w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def get(self, key: str) -> Reply | None:
        try:
            data = json.loads((self.folder / f"{key}.json").read_text("utf-8"))
        except FileNotFoundError:
            return None
        message = data["message"]
        requests = tuple(ToolRequest(**request) for request in message.pop("tool_requests"))
        return Reply(Message(**message, tool_requests=requests), Usage(**data["usage"]), True)

    def put(self, key: str, reply: Reply) -> None:
        # Written aside then renamed: a crash cannot leave half a reply behind.
        partial = self.folder / f"{key}.partial"
        data = {"message": asdict(reply.message), "usage": asdict(reply.usage)}
        partial.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        os.replace(partial, self.folder / f"{key}.json")
