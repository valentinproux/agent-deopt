from itertools import repeat

import pytest

from deopt.agent import Agent, append_trace, read_traces, run_batch
from deopt.contracts import Decision, ToolCall, Trace, Usage
from deopt.llm import LLMError, ScriptedModel
from deopt.llm.fake import asks

HOLD = asks("submit_decision", {"action": "hold", "reason": "écart"})
TRACE = Trace(
    "F1",
    (ToolCall("get_invoice", {"id": "F1"}, {"note": "ligne\nsuivante", "lines": [1, None]}),),
    Decision("pay", "réglé"),
    Usage(2, 1000, 50, 0.01),
    "m",
)


def test_traces_survive_a_round_trip(tmp_path):
    path = tmp_path / "traces.jsonl"
    undecided = Trace("F2", (), None)
    append_trace(path, TRACE)
    append_trace(path, undecided)
    assert read_traces(path) == [TRACE, undecided]


def test_batch_resumes_after_an_interruption(tmp_path, environment):
    path = tmp_path / "runs" / "traces.jsonl"
    with pytest.raises(LLMError):
        run_batch(Agent(ScriptedModel([HOLD, HOLD])), "abcd", lambda _: environment, path)
    assert [trace.case_id for trace in read_traces(path)] == ["a", "b"]

    with open(path, "ab") as file:
        file.write('{"case_id": "c", "é'.encode()[:-1])  # killed in the middle of a write
    model = ScriptedModel(repeat(HOLD))
    traces = run_batch(Agent(model), "abcd", lambda _: environment, path)
    assert [trace.case_id for trace in traces] == ["a", "b", "c", "d"]
    assert read_traces(path) == traces
    assert len(model.seen) == 2


def test_a_file_never_mixes_two_models(tmp_path, environment):
    path = tmp_path / "traces.jsonl"
    append_trace(path, TRACE)
    with pytest.raises(ValueError, match="holds traces of 'm'"):
        run_batch(Agent(ScriptedModel([HOLD])), ["F9"], lambda _: environment, path)
    assert read_traces(path) == [TRACE]
