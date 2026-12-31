"""Shared vocabulary between the invoice environment, the agent, the compiler and the demo.

These types carry no logic. Each part of the project depends on them and not on the others.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Json = Any
Action = Literal["pay", "hold", "manager"]


@dataclass(frozen=True)
class Tool:
    """A function the agent may call. `parameters` is a JSON Schema object."""

    name: str
    description: str
    parameters: Mapping[str, Json]
    writes: bool = False


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Json]
    result: Json


@dataclass(frozen=True)
class Decision:
    action: Action
    reason: str


@dataclass(frozen=True)
class Usage:
    """What a run consumed. `euros` is zero for local models and fakes."""

    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    euros: float = 0.0


@dataclass(frozen=True)
class Trace:
    """One case handled end to end. `decision` is None when the agent failed to decide."""

    case_id: str
    calls: tuple[ToolCall, ...]
    decision: Decision | None
    usage: Usage = field(default_factory=Usage)
    model: str = ""


class Environment(Protocol):
    """The company's systems. The tool named `submit_decision` ends a case."""

    @property
    def tools(self) -> Sequence[Tool]: ...

    def call(self, name: str, arguments: Mapping[str, Json]) -> Json: ...


class Classifier(Protocol):
    """The only semantic step a compiled program may keep: pick one label for a text."""

    def classify(self, text: str, labels: Sequence[str]) -> str: ...


class Executor(Protocol):
    """Anything that can handle a case: the agent, a compiled program, a person."""

    def run(self, case_id: str, environment: Environment) -> Trace: ...
