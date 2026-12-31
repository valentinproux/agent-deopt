import type { ChangeName, Snapshot, State } from "./api";

export const SIDE_NAMES = { unmonitored: "No monitoring", monitored: "With agent-deopt" } as const;
export const STATES: Record<State, string> = {
  fast: "Fast path",
  fallback: "Fallback",
  rebuilding: "Rebuilding",
};
export const ACTIONS = { pay: "Pay", hold: "Hold", manager: "Ask manager" } as const;

export const CHANGES: { name: ChangeName; title: string; detail: string }[] = [
  {
    name: "oral",
    title: "Lower the limit, tell no system",
    detail: "Managers now approve above €5,000, not €10,000. Said aloud, written nowhere.",
  },
  {
    name: "announced",
    title: "Lower the limit, update the policy",
    detail: "Same new limit, but the policy document is updated too.",
  },
  {
    name: "exemption",
    title: "Send transport to a manager",
    detail: "Every transport invoice now needs approval. Written nowhere.",
  },
  {
    name: "new_category",
    title: "Add a supplier category",
    detail: "Marketplace invoices start to arrive. They must be held.",
  },
];

const ALARMS: Record<string, string> = {
  audit: "Audit alarm: re-checked decisions disagree too often",
  document: "The policy document changed",
  guard: "Too many inputs the program has never seen",
  fields: "An invoice field changed",
};

export const EVENTS: Record<string, string> = {
  ...Object.fromEntries(
    Object.entries(ALARMS).map(([kind, text]) => [kind, `${text}. The reference takes over.`]),
  ),
  unknown_input: "An input the program has never seen. The reference decides that invoice.",
  rejected: "The new program failed its test. Collecting more decisions.",
  rebuilt: "The new program passed its test and takes over.",
};

export const invoice = (index: number) => (index + 1).toLocaleString("en-GB");
export const euros = (value: number) => `€${Math.round(value).toLocaleString("en-GB")}`;
export const shortEuros = (value: number) =>
  value >= 1e6 ? `€${+(value / 1e6).toFixed(2)}M` : `€${+(value / 1e3).toFixed(1)}k`;
export const percent = (share: number) => `${(share * 100).toFixed(1)}%`;

/** One sentence that says where the story stands. */
export function story(s: Snapshot): string {
  if (s.position >= s.horizon) return "End of the stream. Reset to replay the same invoices.";
  const state = s.sides.monitored.state;
  const alarm = s.events.findLast((e) => e.kind in ALARMS);
  const change = s.changes.at(-1);
  if (state !== "fast" && alarm)
    return `${ALARMS[alarm.kind]} (invoice ${invoice(alarm.index)}). The reference decides everything on the right while a new program is built.`;
  if (!change) return "Both programs follow the rule. Now change it.";
  const rebuilt = s.events.findLast((e) => e.kind === "rebuilt" && e.index >= change.index);
  if (rebuilt)
    return `The right side has run a rebuilt program since invoice ${invoice(rebuilt.index)}. The left side still applies the old rule and reports nothing.`;
  const since = `The rule changed at invoice ${invoice(change.index)}.`;
  if (change.name === "new_category")
    return `${since} On the right, each invoice from the unknown category goes to the reference.`;
  return `${since} Nothing crashed. On the right, audits re-check 5% of decisions.`;
}
