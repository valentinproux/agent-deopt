from dataclasses import replace
from itertools import repeat

import pytest

from deopt.agent import Agent
from deopt.contracts import Decision
from deopt.llm import LLMError, Message, ScriptedModel
from deopt.llm.fake import asks, says

READ = asks("get_invoice", {"invoice_id": "F1"})
PAY = asks("submit_decision", {"action": "pay", "reason": "conforme"})


def play(script, environment, **options):
    model = ScriptedModel(script)
    return model, Agent(model, **options).run("F1", environment)


def test_a_case_is_read_then_decided(environment):
    model, trace = play([READ, PAY], environment)
    assert trace.decision == Decision("pay", "conforme")
    assert [call.name for call in trace.calls] == ["get_invoice", "submit_decision"]
    assert trace.calls[0].result == {"supplier": "Dupont", "amount": 120.0}
    assert trace.usage.model_calls == 2
    assert trace.model == "scripted"
    assert model.seen[0][0].role == "system" and "F1" in model.seen[0][1].content
    assert '"amount": 120.0' in model.seen[1][-1].content


@pytest.mark.parametrize(
    ("mistake", "explanation"),
    [
        (asks("get_invoice", "{oops"), "illisibles"),
        (asks("get_invoice", "[1]"), "objet JSON"),
        (asks("get_invoice", {}), "manquant : invoice_id"),
        (asks("get_invoice", {"invoice_id": 1}), "type string"),
        (asks("get_invoice", {"invoice_id": "F1", "x": 1}), "inconnu : x"),
        (asks("delete_all", {}), "outil inconnu"),
        (asks("submit_decision", {"action": "refuse", "reason": "r"}), "pay, hold, manager"),
        (asks("submit_decision", {"action": "pay", "reason": " "}), "non vide"),
    ],
)
def test_invalid_calls_are_explained_and_never_reach_the_environment(
    environment, mistake, explanation
):
    model, trace = play([mistake, PAY], environment)
    assert explanation in model.seen[1][-1].content
    assert environment.called == ["submit_decision"]
    assert trace.decision == Decision("pay", "conforme")


def test_malformed_calls_are_cleaned_before_being_sent_again(environment):
    model, _ = play([asks("bad name!", "{oops"), PAY], environment)
    assistant, answer = model.seen[1][-2:]
    assert assistant.tool_requests[0].name == answer.tool_name == "invalid"
    assert assistant.tool_requests[0].arguments == "{}"


def test_errors_of_the_environment_go_back_to_the_model(environment):
    unknown = asks("get_invoice", {"invoice_id": "F404"})
    model, trace = play([unknown, PAY], environment)
    assert "F404" in model.seen[1][-1].content
    assert "error" in trace.calls[0].result


def test_refused_decision_does_not_end_the_case(environment):
    answers = iter([{"error": "motif trop court"}, {"status": "recorded"}])
    environment.call = lambda name, arguments: next(answers)
    _, trace = play([PAY, asks("submit_decision", {"action": "hold", "reason": "b"})], environment)
    assert trace.decision == Decision("hold", "b")


def test_nothing_runs_after_the_decision(environment):
    both = Message("assistant", tool_requests=PAY.tool_requests + READ.tool_requests)
    play([both], environment)
    assert environment.called == ["submit_decision"]


@pytest.mark.parametrize("message", [READ, says("Je réfléchis."), says(""), asks("nope", "{")])
def test_the_loop_always_ends(environment, message):
    model, trace = play(repeat(message), environment, max_turns=5)
    assert trace.decision is None
    assert trace.usage.model_calls == len(model.seen) == 5
    assert all(m.content or m.tool_requests for m in model.seen[-1])


def test_server_errors_are_not_taken_for_a_missing_decision(environment):
    with pytest.raises(LLMError):
        play([READ], environment)


def test_environment_must_offer_submit_decision(environment):
    environment.tools = [replace(environment.tools[0])]
    with pytest.raises(ValueError, match="submit_decision"):
        play([PAY], environment)
