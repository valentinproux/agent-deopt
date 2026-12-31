"""Run many cases, one line per finished case, and pick up where the last run stopped."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from deopt.agent.traces import append_trace, drop_partial_line, read_traces
from deopt.contracts import Environment, Executor, Trace


def run_batch(
    executor: Executor,
    case_ids: Iterable[str],
    environment_for: Callable[[str], Environment],
    path: Path,
) -> list[Trace]:
    """Handle the cases missing from `path` and return every trace of the file.

    An error of the model server or a reached spending cap stops the batch: finished cases are
    safe on disk and the interrupted one starts again next time, in a fresh environment. Only one
    process may write to a given file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    traces = []
    if path.exists():
        drop_partial_line(path)
        traces = read_traces(path)
    done = {trace.case_id for trace in traces}
    for case_id in case_ids:
        if case_id in done:
            continue
        trace = executor.run(case_id, environment_for(case_id))
        if traces and trace.model != traces[0].model:
            raise ValueError(f"{path} holds traces of {traces[0].model!r}, not {trace.model!r}")
        append_trace(path, trace)
        traces.append(trace)
        done.add(case_id)
    return traces
