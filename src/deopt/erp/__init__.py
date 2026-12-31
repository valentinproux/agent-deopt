"""A small fictional company whose supplier invoices an agent has to check."""

from deopt.erp.changes import CHANGES
from deopt.erp.environment import ERP_VERSION, Company, InvoiceEnvironment, load

__all__ = ["CHANGES", "ERP_VERSION", "Company", "InvoiceEnvironment", "load"]
