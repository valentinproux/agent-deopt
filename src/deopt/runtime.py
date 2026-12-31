"""Run a compiled program over a stream, falling back to the reference when it looks stale."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import beta

from deopt.monitor import (
    AlikeRule,
    CountAndEurosDetector,
    EDetector,
    SegmentedEDetector,
    WindowDetector,
)
from deopt.program import Program
from deopt.world import Stream


@dataclass(frozen=True)
class Policy:
    name: str
    always_reference: bool = False
    guards: bool = True
    probe: bool = True
    audit: str | None = None  # None, "uniform", "amount" or "mixed" (half of each)
    detector: str = "e"  # "e", "window", "alike", "segments" or "segments_averaged"
    qualified_tolerance: bool = False  # tolerance measured on held-out traces, not fixed
    probation_rate: float | None = None  # audit rate after a document change; None rebuilds
    recent_traces: bool = False  # rebuild from the most recent half of the traces
    fresh_test: bool = False  # a rebuild must also agree with the very last traces
    resume_audit: bool = False  # audit everything for a while after each rebuild


POLICIES = (
    Policy("reference", always_reference=True),
    Policy("compiled", guards=False, probe=False),
    Policy("guards", probe=False),
    Policy("probes"),
    Policy("window", audit="uniform", detector="window"),
    Policy("audit", audit="uniform"),
    Policy("audit_eur", audit="amount"),
)


SEGMENTS = Policy("segments", audit="uniform", detector="segments")


@dataclass(frozen=True)
class Config:
    audit_rate: float = 0.05
    min_audit_probability: float = 0.02
    tolerated_disagreement: float = 0.04  # reference slips plus normal compilation error
    run_length: float = 5_000  # audits before a false alarm, in expectation, at least
    guard_hits: int = 20  # guard failures among the last `guard_window` that force a rebuild
    guard_window: int = 200
    rebuild_traces: int = 400
    qualify_limit: float = 0.08  # upper confidence bound required to go back to compiled
    probation_audits: int = 200  # expected audits in a probation, whatever its rate
    fresh_traces: int = 40
    fresh_limit: int = 2  # disagreements allowed on the last `fresh_traces`


@dataclass
class Outcome:
    decisions: np.ndarray
    reference_calls: np.ndarray
    alarms: list[tuple[int, str]] = field(default_factory=list)


def _view(stream: Stream, start: int, stop: int) -> pd.DataFrame:
    """The rows as delivered: the field name may have changed."""
    frame = stream.frame.iloc[start:stop]
    if stream.renamed_from is not None and start >= stream.renamed_from:
        frame = frame.rename(columns={"amount": "total_amount"})
    return frame


def upper_bound(errors: int, trials: int, level: float = 0.05) -> float:
    """One-sided Clopper-Pearson bound on an error rate."""
    return 1.0 if errors >= trials else float(beta.ppf(1 - level, errors + 1, trials - errors))


def qualifies(errors: int, trials: int, attempt: int, limit: float) -> bool:
    """The error level is halved at each new attempt, so retrying cannot buy a pass."""
    return upper_bound(errors, trials, 0.05 / 2**attempt) <= limit


def holdout_misses(frame: pd.DataFrame, decisions: np.ndarray, document: int) -> np.ndarray | None:
    """Learn on the first 60% of the traces, return where the rest disagrees, in time order."""
    cut = int(0.6 * len(frame))
    if len(np.unique(decisions[:cut])) < 2:
        return None
    candidate = Program(frame.iloc[:cut], decisions[:cut], document)
    return candidate.run(frame.iloc[cut:]) != decisions[cut:]


def run(
    stream: Stream,
    reference: np.ndarray,
    program: Program,
    policy: Policy,
    past_euros: np.ndarray,
    seed: int,
    config: Config | None = None,
    tolerance: float | None = None,
) -> Outcome:
    """`tolerance` is the disagreement rate allowed to `program`; the default is in `config`."""
    config = config or Config()
    if tolerance is None:
        tolerance = config.tolerated_disagreement
    n = len(stream.truth)
    out = Outcome(np.full(n, -1), np.zeros(n, dtype=bool))
    if policy.always_reference:
        return Outcome(reference.copy(), np.ones(n, dtype=bool))

    draw = np.random.default_rng([seed, 3]).random(n)
    weight = stream.euros / past_euros.mean()
    probability = np.full(n, config.audit_rate)
    if policy.audit in ("amount", "mixed"):
        probability = _amount_probability(stream.euros, past_euros, config)
    if policy.audit == "mixed":
        probability = (probability + config.audit_rate) / 2

    start = 0
    while start < n:
        start = _compiled_phase(
            stream,
            reference,
            program,
            tolerance,
            policy,
            config,
            start,
            draw,
            weight,
            probability,
            out,
        )
        if start >= n:
            break
        program, measured, start = _reference_phase(stream, reference, policy, config, start, out)
        if policy.qualified_tolerance:
            tolerance = measured
        if policy.resume_audit:
            probability[start : start + config.probation_audits] = 1.0
    return out


def _amount_probability(euros: np.ndarray, past: np.ndarray, config: Config) -> np.ndarray:
    """Audit large invoices more often, at the same average rate on past invoices."""

    def raw(values: np.ndarray) -> np.ndarray:
        scaled = config.audit_rate * values / past.mean()
        return np.clip(scaled, config.min_audit_probability, 1.0)

    return np.minimum(raw(euros) * config.audit_rate / raw(past).mean(), 1.0)


def new_detector(policy: Policy, config: Config, program: Program, tolerance: float):
    if policy.detector in ("segments", "segments_averaged"):
        segments = program.known["category"]
        scale = len(segments) if policy.detector == "segments_averaged" else 1
        return SegmentedEDetector(segments, tolerance, scale * config.run_length)
    if policy.detector == "window":
        return WindowDetector()
    if policy.detector == "alike":
        return AlikeRule()
    if policy.audit in ("amount", "mixed"):
        # One observation per invoice, zero when not audited: same false-alarm budget.
        bound = config.audit_rate * tolerance
        kind = EDetector if policy.audit == "amount" else CountAndEurosDetector
        return kind(bound, config.run_length / config.audit_rate)
    return EDetector(tolerance, config.run_length)


def _compiled_phase(
    stream, reference, program, tolerance, policy, config, start, draw, weight, probability, out
) -> int:
    """Run the program until an alarm; return the index where the reference takes over."""
    n = len(stream.truth)
    boundary = stream.renamed_from
    stop = boundary if boundary is not None and start < boundary else n
    view = _view(stream, start, stop)
    if not program.accepts_fields(tuple(view.columns)):
        out.alarms.append((start, "fields"))
        return start
    predicted = program.run(view)
    broken = program.guard(view) if policy.guards else np.zeros(len(view), dtype=bool)
    detector = new_detector(policy, config, program, tolerance) if policy.audit else None
    hits: list[int] = []
    document = program.document
    probation_end = start

    for i in range(start, stop):
        k = i - start
        if policy.probe and stream.document[i] != document:
            if policy.probation_rate is None:
                out.alarms.append((i, "document"))
                return i
            document = stream.document[i]
            probation_end = i + round(config.probation_audits / policy.probation_rate)
        if broken[k]:
            out.decisions[i] = reference[i]
            out.reference_calls[i] = True
            hits = [h for h in hits if h > i - config.guard_window] + [i]
            if len(hits) >= config.guard_hits:
                out.alarms.append((i, "guard"))
                return i + 1
            continue
        out.decisions[i] = predicted[k]
        if detector is None:
            continue
        rate = policy.probation_rate if i < probation_end else probability[i]
        audited = draw[i] < rate
        if audited:
            # The audit happens before payment, so an audited invoice gets the reference decision.
            out.reference_calls[i] = True
            out.decisions[i] = reference[i]
        disagree = float(audited and predicted[k] != reference[i])
        if policy.audit == "amount":
            alarm = detector.update(config.audit_rate * weight[i] / rate * disagree)
        elif policy.audit == "mixed":
            counted = config.audit_rate / rate * disagree
            alarm = detector.update(counted, weight[i] * counted)
        elif policy.detector == "alike":
            alarm = disagree and detector.update(predicted[k], reference[i])
        elif policy.detector in ("segments", "segments_averaged"):
            alarm = audited and detector.update(view["category"].iat[k], disagree)
        else:
            alarm = audited and detector.update(disagree)
        if alarm:
            out.alarms.append((i, "audit"))
            return i + 1
    if stop < n:
        # A missing field crashes loudly even without guards.
        out.alarms.append((stop, "fields"))
    return stop


def _reference_phase(
    stream, reference, policy, config, start, out
) -> tuple[Program | None, float | None, int]:
    """Let the reference decide, rebuild from its traces, return once the rebuild qualifies.

    Returns the program, the tolerance its qualification supports, and where it takes over.
    """
    n = len(stream.truth)
    boundary = stream.renamed_from
    limit = boundary if boundary is not None and start < boundary else n
    collected = config.rebuild_traces
    attempt = 0
    while start + collected <= limit:
        stop = start + collected
        kept = max(config.rebuild_traces, collected // 2) if policy.recent_traces else collected
        view = _view(stream, stop - kept, stop)
        labels = reference[stop - kept : stop]
        document = int(stream.document[stop - 1])
        attempt += 1
        misses = holdout_misses(view, labels, document)
        accepted = misses is not None and qualifies(
            misses.sum(), len(misses), attempt, config.qualify_limit
        )
        if accepted and policy.fresh_test:
            # The bound assumes one rule throughout; a change during collection breaks it.
            accepted = misses[-config.fresh_traces :].sum() <= config.fresh_limit
        if accepted:
            out.decisions[start:stop] = reference[start:stop]
            out.reference_calls[start:stop] = True
            return Program(view, labels, document), upper_bound(misses.sum(), len(misses)), stop
        collected += config.rebuild_traces // 2
    out.decisions[start:limit] = reference[start:limit]
    out.reference_calls[start:limit] = True
    if limit < n:
        return _reference_phase(stream, reference, policy, config, limit, out)
    return None, None, n
