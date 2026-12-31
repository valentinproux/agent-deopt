import type { Action } from "../api";

export interface Line {
  line: number;
  description: string;
  quantity: number;
  unit_price: number;
  amount: number;
}

/** What the company's tools return for one invoice. */
export interface InvoiceFile {
  case_id: string;
  invoice: {
    issued_on: string;
    iban_last4: string;
    lines: Line[];
    total_excl_tax: number;
    vat: number;
    total_incl_tax: number;
    message: string;
  };
  order: { order_id: string; ordered_on: string; lines: Line[]; total_excl_tax: number } | null;
  receipts:
    | { receipt_id: string; received_on: string; lines: { line: number; quantity: number }[] }[]
    | null;
  supplier: { supplier_id: string; name: string; city: string; status: string; iban_last4: string };
  policy: { title: string; text: string };
}

export interface Reveal {
  program: Action;
  person: Action;
}

export interface Answered extends Reveal {
  case_id: string;
  by: "visitor" | "colleague";
}

export interface Pattern {
  sentence: string;
  fitting_agreements: number;
  agreements: number;
  closest_below: number | null;
}

export interface Monitor {
  checked: number;
  reviews: number;
  disagreements: number;
  evidence: number;
  threshold: number;
  alarm_after: number | null;
  missing: number;
  missing_rate: number;
  warnings: string[];
  patterns: Pattern[];
}

export interface ReviewState {
  id: string;
  told: boolean;
  file: InvoiceFile | null;
  reveal: Reveal | null;
  answered: Answered[];
  monitor: Monitor;
}

export async function post(path: string, body: object = {}): Promise<ReviewState> {
  const response = await fetch(`/api/reviews${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (response.status === 404) throw new Error("This review has expired after a long pause.");
  if (response.status === 409) throw new Error("This invoice was already answered elsewhere.");
  if (!response.ok) throw new Error("The demo server did not answer. Check that the API is running.");
  return response.json();
}
