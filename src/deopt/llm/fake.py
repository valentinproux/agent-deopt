"""A model that recites a script, to test agents without a network or a key."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence

from deopt.contracts import Json, Tool, Usage
from deopt.llm.chat import LLMError, Message, Reply, ToolRequest


def says(text: str) -> Message:
    return Message("assistant", text)


def asks(name: str, arguments: Json, request_id: str = "request01") -> Message:
    """One tool call. A string is sent as is, which allows invalid JSON."""
    text = arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False)
    return Message("assistant", tool_requests=(ToolRequest(request_id, name, text),))


class ScriptedModel:
    """Plays `script` in order and keeps what it was sent in `seen`. The script may be endless."""

    name = "scripted"

    def __init__(self, script: Iterable[Message]) -> None:
        self._script = iter(script)
        self.seen: list[tuple[Message, ...]] = []

    def chat(self, messages: Sequence[Message], tools: Sequence[Tool]) -> Reply:
        self.seen.append(tuple(messages))
        try:
            message = next(self._script)
        except StopIteration:
            raise LLMError("the script is over") from None
        return Reply(message, Usage(model_calls=1))
