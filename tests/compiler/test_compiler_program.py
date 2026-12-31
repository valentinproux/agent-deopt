from dataclasses import replace

import pytest
from toy_company import (
    LABELS,
    TOOLS,
    Company,
    KeywordClassifier,
    ToyEnvironment,
    add_noise,
    case_ids,
    traces,
)

from deopt.compiler import (
    CompilationError,
    Program,
    ProgramExecutor,
    TextLabel,
    compile_traces,
    complete_traces,
)
from deopt.contracts import Tool

COMPANY = Company(2, disputes=True)
MESSAGE = TextLabel("message", ("get_invoice.message",), LABELS)
HELD_OUT = case_ids(10_000, 300)


@pytest.fixture(scope="module")
def program() -> Program:
    noisy = add_noise(traces(COMPANY, 600), COMPANY, errors=0.05)
    return compile_traces(noisy, TOOLS, [MESSAGE], KeywordClassifier())


def outcomes(program: Program, company: Company, cases=HELD_OUT):
    executor = ProgramExecutor(program, KeywordClassifier())
    return [(c, executor.attempt(c, company.environment(c))) for c in cases]


def test_it_recovers_the_rule_from_noisy_traces(program):
    decided = [(c, o.trace.decision) for c, o in outcomes(program, COMPANY) if o.trace.decision]
    right = sum(decision.action == COMPANY.truth(case) for case, decision in decided)
    assert len(decided) >= 0.95 * len(HELD_OUT)
    assert right >= 0.95 * len(decided)


def test_it_submits_and_records_its_calls(program):
    environment = COMPANY.environment(HELD_OUT[0])
    trace = ProgramExecutor(program, KeywordClassifier()).run(HELD_OUT[0], environment)
    assert environment.submitted == [trace.decision.action]
    assert trace.calls[-1].name == "submit_decision"
    assert trace.usage.model_calls == 1


@pytest.mark.parametrize(
    ("change", "kind", "where"),
    [
        ({"policy": "New rules."}, "document", "read_policy"),
        ({"renamed": (("get_invoice.amount", "net"),)}, "shape", "get_invoice"),
        ({"renamed": (("get_receipts.receipts", "items"),)}, "shape", "get_receipts"),
        ({"new_category": "transport"}, "category", "get_supplier.category"),
    ],
)
def test_a_visible_change_stops_the_program(program, change, kind, where):
    changed = replace(COMPANY, **change)
    classifier = KeywordClassifier()
    case = next(c for c in HELD_OUT if COMPANY.records(c)["get_invoice"]["order_id"])
    environment = changed.environment(case)
    outcome = ProgramExecutor(program, classifier).attempt(case, environment)
    assert outcome.trace.decision is None
    assert (kind, where) in {(b.kind, b.where) for b in outcome.broken}
    assert environment.submitted == [] and classifier.calls == 0


class Tampered(ToyEnvironment):
    """Rewrites one field of the invoice."""

    def __init__(self, case_id, **fields):
        super().__init__(COMPANY, case_id)
        self.fields = fields

    def call(self, name, arguments):
        result = super().call(name, arguments)
        return {**result, **self.fields} if name == "get_invoice" else result


@pytest.mark.parametrize(
    ("fields", "kind"),
    [({"amount": 10_000_000}, "range"), ({"amount": "12.50"}, "type"), ({"amount": None}, "type")],
)
def test_an_unusual_value_stops_the_program(program, fields, kind):
    case = HELD_OUT[0]
    executor = ProgramExecutor(program, KeywordClassifier())
    outcome = executor.attempt(case, Tampered(case, **fields))
    assert outcome.trace.decision is None
    assert kind in {b.kind for b in outcome.broken}


def test_a_removed_tool_stops_the_program(program):
    environment = COMPANY.environment(HELD_OUT[0])
    environment.tools = tuple(t for t in TOOLS if t.name != "get_receipts")
    outcome = ProgramExecutor(program, KeywordClassifier()).attempt(HELD_OUT[0], environment)
    assert [(b.kind, b.where) for b in outcome.broken] == [("tool", "get_receipts")]


def test_an_unknown_label_stops_the_program(program):
    class Confused:
        def classify(self, text, labels):
            return "poetry"

    executor = ProgramExecutor(program, Confused())
    outcomes_ = [executor.attempt(c, COMPANY.environment(c)) for c in HELD_OUT[:20]]
    assert all(o.trace.decision is None for o in outcomes_)
    assert outcomes_[0].broken[0].where == "label(message)"


def test_a_change_without_trace_goes_unseen(program):
    """The reason audits exist: nothing in the inputs betrays an oral instruction."""
    decided = [c for c, o in outcomes(program, COMPANY) if o.trace.decision]
    silent = Company(2, disputes=False)
    still = [c for c, o in outcomes(program, silent) if o.trace.decision]
    assert still == decided
    assert any(COMPANY.truth(c) != silent.truth(c) for c in decided)


def test_json_round_trip(program):
    text = program.to_json()
    loaded = Program.from_json(text)
    assert loaded == program and loaded.to_json() == text
    before = [o for _, o in outcomes(program, COMPANY, HELD_OUT[:50])]
    assert [o for _, o in outcomes(loaded, COMPANY, HELD_OUT[:50])] == before


def test_another_version_is_refused(program):
    with pytest.raises(ValueError, match="version 1"):
        Program.from_json(program.to_json().replace('"version": 1', '"version": 2'))


def test_compilation_is_deterministic_and_counts_its_evidence():
    company = Company(3)
    examples = traces(company, 200)
    examples[0] = replace(examples[0], decision=None)
    first, second = compile_traces(examples, TOOLS), compile_traces(examples, TOOLS)
    assert first == second
    assert first.evidence == {
        "traces": 200,
        "undecided": 1,
        "incomplete": 0,
        "learned_from": 199,
    }


def test_skipped_reads_are_refused_then_completed():
    """An agent that stops at a blocked supplier or a large amount leaves a biased sample."""
    company = Company(3)
    lazy = []
    for trace in traces(company, 300):
        needed = trace.calls
        if trace.decision.action != "pay":
            needed = tuple(c for c in trace.calls if c.name != "get_receipts")
        lazy.append(replace(trace, calls=needed))
    with pytest.raises(CompilationError, match="get_receipts before"):
        compile_traces(lazy, TOOLS)

    class AnyCase:
        tools = TOOLS

        def call(self, name, arguments):
            assert name == "get_receipts"
            case = arguments["order_id"].replace("PO-", "INV-")
            return company.environment(case).call(name, arguments)

    completed = complete_traces(lazy, TOOLS, AnyCase())
    assert compile_traces(completed, TOOLS) == compile_traces(traces(company, 300), TOOLS)


def test_unsafe_or_unjustified_programs_are_refused():
    company = Company(3)
    examples = traces(company, 60)
    with pytest.raises(CompilationError, match="not enough"):
        compile_traces(examples[:5], TOOLS)
    with pytest.raises(CompilationError, match="read-only"):
        writes = [Tool(t.name, "", {}, writes=t.name == "get_supplier") for t in TOOLS]
        compile_traces(examples, writes)
    with pytest.raises(CompilationError, match="2 versions of read_policy"):
        compile_traces([*examples, *traces(Company(3, policy="Other."), 30)], TOOLS)
    with pytest.raises(CompilationError, match="read_policy never read"):
        unread = [
            replace(t, calls=tuple(c for c in t.calls if c.name != "read_policy")) for t in examples
        ]
        compile_traces(unread, TOOLS)
    with pytest.raises(CompilationError, match="classifier"):
        compile_traces(examples, TOOLS, [MESSAGE])


def test_diverging_origins_stop_the_program():
    """Two fields always named the same order. The traces cannot say which one the agent used."""
    company = Company(4)

    class TwoReferences(ToyEnvironment):
        other = None

        def call(self, name, arguments):
            result = super().call(name, arguments)
            if name == "get_invoice":
                return {**result, "reference": self.other or result["order_id"]}
            return result

    examples = []
    for trace in traces(company, 100):
        environment = TwoReferences(company, trace.case_id)
        calls = [
            replace(c, result=environment.call(c.name, c.arguments))
            if c.name == "get_invoice"
            else c
            for c in trace.calls
        ]
        examples.append(replace(trace, calls=tuple(calls)))
    executor = ProgramExecutor(compile_traces(examples, TOOLS))
    case = next(c for c in case_ids(200, 50) if company.truth(c) == "pay")
    environment = TwoReferences(company, case)
    assert executor.run(case, environment).decision.action == "pay"
    environment.other = "PO-99999"
    outcome = executor.attempt(case, environment)
    assert outcome.trace.decision is None
    assert {b.kind for b in outcome.broken} == {"equality"}
