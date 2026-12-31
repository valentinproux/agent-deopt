import type { Snapshot } from "./api";
import { CHANGES, EVENTS, invoice } from "./copy";

export function Log({ snapshot }: { snapshot: Snapshot }) {
  const changes = snapshot.changes.map(({ name, index }) => ({
    index,
    kind: "change",
    text: `You changed the rule: ${CHANGES.find((c) => c.name === name)!.title.toLowerCase()}.`,
  }));
  const events = snapshot.events.map(({ index, kind }) => ({ index, kind, text: EVENTS[kind] ?? kind }));
  // Changes first, so that a stable sort keeps the cause before its effect on the same invoice.
  const entries = [...changes, ...events].sort((a, b) => a.index - b.index).reverse();
  return (
    <section className="log" aria-labelledby="log-title">
      <h2 id="log-title">Log</h2>
      {entries.length === 0 && <p>Nothing yet. Changes and alarms appear here.</p>}
      <ol tabIndex={entries.length > 4 ? 0 : undefined} aria-labelledby="log-title">
        {entries.map(({ index, kind, text }) => (
          <li key={`${kind}-${index}-${text}`} className={kind === "change" ? "by-you" : undefined}>
            <span>{invoice(index)}</span>
            {text}
          </li>
        ))}
      </ol>
    </section>
  );
}
