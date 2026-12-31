import { ACTIONS, percent } from "../copy";
import type { Answered, Monitor } from "./api";

const count = (value: number) => Math.round(value).toLocaleString("en-GB");

function State({ monitor }: { monitor: Monitor }) {
  const { alarm_after, evidence, threshold, reviews, disagreements, checked } = monitor;
  // Evidence multiplies with each disagreement, so a linear bar would stay flat until the end.
  const filled = Math.min(1, Math.log1p(evidence) / Math.log1p(threshold));
  return (
    <>
      <p className={alarm_after ? "alarm ringing" : "alarm"} role="status">
        {alarm_after ? `Alarm after ${count(alarm_after)} reviews` : "No alarm"}
      </p>
      <div className="evidence" aria-hidden="true">
        <span style={{ width: `${filled * 100}%` }} />
      </div>
      <p className="soft">
        Evidence of a change: {count(evidence)}, alarm at {count(threshold)} (bar on a log scale)
      </p>
      <dl>
        <div>
          <dt>Checked by the program</dt>
          <dd>{count(checked)}</dd>
        </div>
        <div>
          <dt>Re-checked by a person</dt>
          <dd>{count(reviews)}</dd>
        </div>
        <div>
          <dt>Disagreements</dt>
          <dd>{count(disagreements)}</dd>
        </div>
        <div>
          <dt>Left unanswered</dt>
          <dd>
            {count(monitor.missing)} <small>({percent(monitor.missing_rate)})</small>
          </dd>
        </div>
      </dl>
    </>
  );
}

export function MonitorPanel({ monitor, answered }: { monitor: Monitor; answered: Answered[] }) {
  return (
    <section className="monitor" aria-labelledby="monitor-title">
      <div>
        <h2 id="monitor-title">Is the program still right?</h2>
        <State monitor={monitor} />
        {monitor.warnings.map((warning) => (
          <p key={warning} className="warning">
            {warning}
          </p>
        ))}
      </div>

      <div>
        {monitor.alarm_after !== null && (
          <div className="patterns">
            <h2>What the disagreements have in common</h2>
            {monitor.patterns.length === 0 && <p>Nothing simple. Read them one by one.</p>}
            <ul>
              {monitor.patterns.map((p) => (
                <li key={p.sentence}>
                  <b>{p.sentence}</b>
                  <span className="soft">
                    {p.fitting_agreements} of {p.agreements} comparable agreements also fit.
                    {p.closest_below !== null &&
                      ` Highest agreed value below: ${p.closest_below.toLocaleString("en-GB")}.`}
                  </span>
                </li>
              ))}
            </ul>
            <p className="soft">A lead to write the missing rule, not a proof.</p>
          </div>
        )}
        <h2>Latest answers</h2>
        {answered.length === 0 ? (
          <p className="soft">None yet. The program's decision appears here once you have answered.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th scope="col">Invoice</th>
                <th scope="col">Person</th>
                <th scope="col">Program</th>
                <th scope="col">Answered by</th>
              </tr>
            </thead>
            <tbody>
              {answered.map((row) => (
                <tr key={row.case_id} className={row.person === row.program ? undefined : "differs"}>
                  <th scope="row">{row.case_id}</th>
                  <td>{ACTIONS[row.person]}</td>
                  <td>
                    {ACTIONS[row.program]}
                    {row.person !== row.program && <span className="hidden"> (disagreement)</span>}
                  </td>
                  <td>{row.by === "visitor" ? "you" : "colleague"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
