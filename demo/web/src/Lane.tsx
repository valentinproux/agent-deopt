import type { Side, SideName } from "./api";
import { euros, percent, SIDE_NAMES, STATES } from "./copy";

function detail(name: SideName, side: Side): string {
  if (name === "unmonitored") return "No alarm, whatever happens";
  if (side.state === "fast" || !side.progress) return "5% of decisions audited";
  const [done, needed] = side.progress;
  return side.state === "fallback"
    ? `Reference decides, ${done} of ${needed} examples`
    : `Testing new program, ${done} of ${needed}`;
}

export function Lane({ name, side }: { name: SideName; side: Side }) {
  return (
    <section className={`lane lane-${name}`} aria-labelledby={`lane-${name}`}>
      <h2 id={`lane-${name}`}>{SIDE_NAMES[name]}</h2>
      <p className="loss">
        <strong>{euros(side.wrongly_paid)}</strong>
        <span>paid against the rule</span>
      </p>
      <dl>
        <div className={`state state-${side.state}`}>
          <dt>State</dt>
          <dd>
            <b>{STATES[side.state]}</b>
            <small>{detail(name, side)}</small>
          </dd>
        </div>
        <div>
          <dt>Sent to the reference</dt>
          <dd>
            <b>{percent(side.reference_share)}</b>
            <small>of invoices</small>
          </dd>
        </div>
      </dl>
    </section>
  );
}
