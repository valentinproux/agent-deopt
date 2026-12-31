import json
from itertools import chain, repeat

import pytest

from deopt.agent import read_traces
from deopt.contracts import Usage
from deopt.llm import LLMError, Message, Reply, ScriptedModel
from deopt.llm.fake import asks, says
from deopt.study2 import gate, ledger
from deopt.study2.report import needed
from deopt.study2.scoring import baselines, floor

PAY = asks("submit_decision", {"action": "pay", "reason": "tout va bien"})


def perfect(sample, cases):
    """Read the invoice and the policy, then give the right answer."""
    return chain.from_iterable(
        (
            asks("get_invoice", {"invoice_id": case}),
            asks("read_policy", {}),
            asks(
                "submit_decision",
                {"action": sample.company.truth[case].decision.action, "reason": "vérifié"},
            ),
        )
        for case in cases
    )


def events():
    return [json.loads(line) for line in ledger.LEDGER.read_text("utf-8").splitlines()]


def test_a_perfect_agent_passes(test_sample):
    model = ScriptedModel(perfect(test_sample, test_sample.cases))
    folder = gate.run(model, use_test_set=True)
    report = (folder / "rapport.md").read_text("utf-8")
    minimum = needed(100, floor(baselines(test_sample)))
    assert f"**PASSE** (il fallait {minimum} bonnes décisions sur 100)" in report
    assert "| Tours de modèle | 3,0 | 3 | 300 |" in report
    assert "Attention" not in report
    assert "Erreurs : 0 sur 100" in (folder / "erreurs.md").read_text("utf-8")
    start, end = events()
    assert (start["event"], start["model"]) == ("start", "scripted")
    assert (end["right"], end["total"], end["passes"]) == (100, 100, True)


def test_paying_everything_fails_and_shows_the_serious_errors_first(test_sample):
    folder = gate.run(ScriptedModel(repeat(PAY)), use_test_set=True)
    report = (folder / "rapport.md").read_text("utf-8")
    truth = [
        verdict.decision.action for verdict in map(test_sample.company.truth.get, test_sample.cases)
    ]
    assert "NE PASSE PAS" in report
    assert f"Payées alors qu'il fallait bloquer : {truth.count('hold')}, soit" in report
    details = (folder / "erreurs.md").read_text("utf-8")
    titles = [line for line in details.splitlines() if line.startswith("## ")]
    assert len(titles) == 100 - truth.count("pay")
    assert ["grave" in title for title in titles] == sorted(
        ("grave" in title for title in titles), reverse=True
    )
    assert "**Jeu de test.**" in details
    assert "**Jamais obtenu** : get_invoice, read_policy, get_supplier" in details


def test_never_deciding_counts_as_wrong(tuning):
    folder = gate.run(ScriptedModel(repeat(says("Je réfléchis."))))
    report = (folder / "rapport.md").read_text("utf-8")
    assert "Justesse : 0,0 % (0 sur 30)" in report
    assert "Sans décision : 30" in report
    assert "PASSE" not in report  # no verdict on the tuning invoices
    assert not ledger.LEDGER.exists()


def test_a_failure_in_the_middle_resumes_without_redoing_anything(test_sample):
    cases = test_sample.cases
    with pytest.raises(LLMError):
        gate.run(ScriptedModel(perfect(test_sample, cases[:40])), use_test_set=True)
    assert [event["event"] for event in events()] == ["start"]  # the attempt is on record

    rest = ScriptedModel(perfect(test_sample, cases[40:]))
    folder = gate.run(rest, use_test_set=True)
    assert len(rest.seen) == 3 * 60
    assert [trace.case_id for trace in read_traces(folder / "traces.jsonl")] == list(cases)
    assert "**PASSE**" in (folder / "rapport.md").read_text("utf-8")


def test_a_second_version_on_the_test_set_is_reported(monkeypatch):
    first = gate.run(ScriptedModel(repeat(PAY)), use_test_set=True)
    monkeypatch.setattr(ledger, "code_fingerprint", lambda: "retouched")
    second = gate.run(ScriptedModel(repeat(PAY)), use_test_set=True)
    assert first != second
    assert "avec 2 versions différentes" in (second / "rapport.md").read_text("utf-8")


def test_the_test_set_needs_the_flag_and_cannot_be_sampled():
    with pytest.raises(SystemExit):
        gate.main(["--use-test-set", "--limit", "5"])
    assert not ledger.LEDGER.exists()


class ShortContext:
    """Reads at most `size` tokens and says nothing about the rest, like a local server."""

    name = "local"

    def __init__(self, size):
        self.size = size

    def chat(self, messages, tools):
        words = sum(len(message.content.split()) for message in messages)
        return Reply(Message("assistant", "OK"), Usage(1, min(words, self.size), 1))


def test_a_server_that_cuts_the_conversation_is_refused():
    gate.check_context(ShortContext(16_384))
    with pytest.raises(ValueError, match="4096 jetons"):
        gate.check_context(ShortContext(4_096))


def test_a_silent_server_gives_a_clear_message(monkeypatch):
    monkeypatch.setattr(gate, "model_from_env", lambda: ScriptedModel([]))
    with pytest.raises(SystemExit, match="Le modèle ne répond pas"):
        gate.main([])
