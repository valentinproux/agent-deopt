"""The chat interface every model implements: messages and tools in, one reply out."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

from deopt.contracts import Tool, Usage


class LLMError(Exception):
    """The model could not answer. The message never contains the API key."""


@dataclass(frozen=True)
class ToolRequest:
    """A call the model asks for. `arguments` is raw text: the model may write invalid JSON."""

    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""
    tool_requests: tuple[ToolRequest, ...] = ()  # assistant only
    tool_name: str = ""  # tool only
    tool_request_id: str = ""  # tool only


@dataclass(frozen=True)
class Reply:
    """`usage` is what the call cost when it was made, even if it now comes from the cache."""

    message: Message
    usage: Usage = field(default_factory=Usage)
    cached: bool = False


class ChatModel(Protocol):
    @property
    def name(self) -> str: ...

    def chat(self, messages: Sequence[Message], tools: Sequence[Tool]) -> Reply: ...
