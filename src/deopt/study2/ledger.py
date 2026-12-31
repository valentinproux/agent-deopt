"""A record of every use of the test set, kept in git: tuning on it cannot go unnoticed."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import deopt
from deopt.agent.loop import SYSTEM_PROMPT
from deopt.contracts import Json

LEDGER = Path("results/etude2/passages-test.jsonl")
CODE = ("contracts.py", "agent", "erp", "llm", "study2/sample.py")


def prompt_fingerprint() -> str:
    return hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:12]


def code_fingerprint() -> str:
    """Changes with anything that can change an answer: agent, tools, invoices, model access."""
    root = Path(deopt.__file__).parent
    digest = hashlib.sha256()
    for name in CODE:
        path = root / name
        for file in sorted(path.rglob("*.py")) if path.is_dir() else [path]:
            digest.update(str(file.relative_to(root)).encode() + b"\0" + file.read_bytes() + b"\0")
    return digest.hexdigest()[:12]


def record(event: str, model: str, **details: Json) -> None:
    entry = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "event": event,
        "model": model,
        "prompt": prompt_fingerprint(),
        "code": code_fingerprint(),
        **details,
    }
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, "a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")


def versions_tried(model: str) -> int:
    """How many versions of the prompt or code this model has met the test set with."""
    if not LEDGER.exists():
        return 0
    entries = [json.loads(line) for line in LEDGER.read_text("utf-8").splitlines()]
    return len({entry["code"] for entry in entries if entry["model"] == model})
