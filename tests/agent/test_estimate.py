from deopt.agent import append_trace
from deopt.agent.__main__ import main, tokens_per_case
from deopt.contracts import Trace, Usage


def test_token_estimate_counts_the_growing_history():
    # Turns send 100, then 100 + 15, then 100 + 30 tokens.
    assert tokens_per_case(turns=3, prompt=100, result=10, reply=5) == (345, 15)


def test_dry_run_uses_the_pilot_and_warns_about_the_cap(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DEOPT_LLM_DIR", str(tmp_path))
    monkeypatch.setenv("DEOPT_BUDGET_EUR", "0.1")
    pilot = tmp_path / "pilot.jsonl"
    append_trace(pilot, Trace("F1", (), None, Usage(2, 1000, 50)))
    options = ["--cases", "1000", "--model", "ministral-8b-2512", "--pilot", str(pilot)]
    main(options)
    output = capsys.readouterr().out
    assert "1000 in, 50 out (measured on 1 pilot cases)" in output
    assert "0.20 euros" in output
    assert "stopped by the spending cap" in output
