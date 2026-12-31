import pytest

from deopt.contracts import Tool

INVOICES = {"F1": {"supplier": "Dupont", "amount": 120.0}}


def tool(name, writes=False, **properties):
    schema = {"type": "object", "properties": properties, "required": list(properties)}
    return Tool(name, name, schema, writes)


class TinyEnvironment:
    """Two tools and one invoice, enough to exercise the loop."""

    tools = (
        tool("get_invoice", invoice_id={"type": "string"}),
        tool(
            "submit_decision",
            writes=True,
            action={"type": "string", "enum": ["pay", "hold", "manager"]},
            reason={"type": "string"},
        ),
    )

    def __init__(self):
        self.called = []

    def call(self, name, arguments):
        self.called.append(name)
        if name == "get_invoice":
            invoice_id = arguments["invoice_id"]
            return INVOICES.get(invoice_id, {"error": f"facture introuvable : {invoice_id}"})
        return {"status": "recorded"}


@pytest.fixture
def environment():
    return TinyEnvironment()
