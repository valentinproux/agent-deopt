export type SideName = "unmonitored" | "monitored";
export type ChangeName = "oral" | "announced" | "exemption" | "new_category";
export type State = "fast" | "fallback" | "rebuilding";
export type Action = "pay" | "hold" | "manager";
export type Source = "program" | "audit" | "reference";

export interface Side {
  state: State;
  progress: [number, number] | null;
  wrongly_paid: number;
  reference_share: number;
}

export interface Verdict {
  action: Action;
  source: Source;
  wrongly_paid: boolean;
}

export interface Row extends Record<SideName, Verdict> {
  index: number;
  amount: number;
  category: string;
}

export interface CurvePoint extends Record<SideName, number> {
  count: number;
}

export interface LogEvent {
  index: number;
  kind: string;
}

export interface Snapshot {
  id: string;
  position: number;
  horizon: number;
  changes: { name: ChangeName; index: number }[];
  sides: Record<SideName, Side>;
  rows: Row[];
  curve: CurvePoint[];
  events: LogEvent[];
}

async function post(path: string, body: object): Promise<Snapshot> {
  const response = await fetch(`/api/simulations${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (response.status === 404) throw new Error("This simulation has expired after a long pause.");
  if (!response.ok) throw new Error("The demo server did not answer. Check that the API is running.");
  return response.json();
}

export const create = () => post("", {});
export const advance = (id: string, count: number) => post(`/${id}/advance`, { count });
export const change = (id: string, name: ChangeName) => post(`/${id}/change`, { name });
