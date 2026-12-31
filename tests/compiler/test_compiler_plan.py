import random

import pytest
from toy_company import Company, add_noise, traces

from deopt.compiler.features import case_fields, feature_value, schema
from deopt.compiler.plan import CompilationError, infer_plan, replay
from deopt.contracts import Decision, ToolCall, Trace

DOCUMENTS = ("read_policy",)


def lookup_trace(number: int, record: dict, reference: str) -> Trace:
    calls = (
        ToolCall("get_record", {"id": f"C{number}"}, record),
        ToolCall("lookup", {"reference": reference}, {"found": True}),
    )
    return Trace(f"C{number}", calls, Decision("pay", ""))


def origins(plan):
    return {(step.tool, b.argument): (b.origin, b.value) for step in plan for b in step.bindings}


@pytest.mark.parametrize("noise", [False, True])
def test_every_argument_is_traced_to_its_origin(noise):
    company = Company(1)
    examples = traces(company, 100)
    if noise:
        examples = add_noise(examples, company, 0.05)
    plan = infer_plan(examples, DOCUMENTS, 0.95, 0.1)
    assert origins(plan) == {
        ("get_invoice", "invoice_id"): ("case_id", "case_id"),
        ("get_purchase_order", "order_id"): ("field", "get_invoice.order_id"),
        ("get_receipts", "order_id"): ("field", "get_invoice.order_id"),
        ("get_supplier", "supplier_id"): ("field", "get_invoice.supplier_id"),
    }
    assert plan[0].tool == "read_policy"
    assert all(b.support == b.seen for step in plan for b in step.bindings)
    assert all(not replay(trace, plan)[1] for trace in examples)


def test_a_rarely_used_tool_is_not_in_the_plan():
    examples = traces(Company(1), 50)
    extra = ToolCall("get_weather", {"city": "Lyon"}, {"sky": "blue"})
    examples[0] = Trace("INV-00000", (extra, *examples[0].calls), examples[0].decision)
    assert "get_weather" not in {step.tool for step in infer_plan(examples, DOCUMENTS, 0.95, 0.1)}


def test_two_partial_origins_are_refused():
    rng = random.Random(0)
    examples = []
    for number in range(40):
        record = {"billing": f"B{number}", "shipping": f"S{number}"}
        examples.append(lookup_trace(number, record, record[rng.choice(["billing", "shipping"])]))
    with pytest.raises(CompilationError, match="no single origin explains argument 'reference'"):
        infer_plan(examples, (), 0.95, 0.1)


def test_an_unexplained_argument_is_refused():
    examples = [lookup_trace(n, {"code": f"x{n}"}, f"X{n}") for n in range(20)]
    with pytest.raises(CompilationError, match="Best: none"):
        infer_plan(examples, (), 0.95, 0.1)


def test_equivalent_origins_are_kept_as_rivals():
    examples = [lookup_trace(n, {"billing": f"B{n}", "main": f"B{n}"}, f"B{n}") for n in range(20)]
    binding = infer_plan(examples, (), 0.95, 0.1)[1].bindings[0]
    assert (binding.value, binding.rivals) == ("get_record.billing", ("get_record.main",))


def test_a_single_observed_value_is_a_constant():
    examples = [lookup_trace(n, {"currency": "EUR"}, "EUR") for n in range(20)]
    binding = infer_plan(examples, (), 0.95, 0.1)[1].bindings[0]
    assert (binding.origin, binding.value) == ("constant", "EUR")
    assert binding.rivals == ("get_record.currency",)


INVOICE = {
    "total": 30,
    "lines": [
        {"line": 1, "quantity": 4, "price": 5},
        {"line": 2, "quantity": 2, "price": 5},
    ],
}
RECEIPTS = {
    "receipts": [
        {"lines": [{"line": 1, "quantity": 1}, {"line": 2, "quantity": 2}]},
        {"lines": [{"line": 1, "quantity": 1}]},
    ]
}


@pytest.mark.parametrize(
    ("feature", "value"),
    [
        ("invoice.total", 30),
        ("count(invoice.lines)", 2),
        ("sum(invoice.lines[].quantity)", 6),
        ("count(receipts.receipts[].lines)", 3),
        (
            "ratio(sum(receipts.receipts[].lines[].quantity), sum(invoice.lines[].quantity))",
            0.666666667,
        ),
        ("lowest(receipts.receipts[].lines[].quantity, invoice.lines[].quantity, line)", 0.5),
        ("highest(receipts.receipts[].lines[].quantity, invoice.lines[].quantity, line)", 1),
        ("invoice.unknown", None),
        ("ratio(invoice.total, invoice.unknown)", None),
    ],
)
def test_derived_features(feature, value):
    fields = case_fields("C1", {"invoice": INVOICE, "receipts": RECEIPTS})
    assert feature_value(feature, fields) == value


def test_an_empty_list_counts_as_zero_and_an_unread_one_as_missing():
    lowest = "lowest(receipts.receipts[].lines[].quantity, invoice.lines[].quantity, line)"
    empty = case_fields("C1", {"invoice": INVOICE, "receipts": {"receipts": []}})
    unread = case_fields("C1", {"invoice": INVOICE})
    assert feature_value("sum(receipts.receipts[].lines[].quantity)", empty) == 0
    assert feature_value(lowest, empty) == 0
    assert feature_value(lowest, unread) is None


def test_schema_sees_inside_lists():
    assert schema("t", {"a": 1, "items": [{"b": None}, {"b": "x"}]}) == {
        "t.a": {"number"},
        "t.items": {"list"},
        "t.items[].b": {"null", "string"},
    }
