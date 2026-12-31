import type { Row, Verdict } from "./api";
import { ACTIONS, euros, invoice, SIDE_NAMES } from "./copy";

function Decision({ verdict }: { verdict: Verdict }) {
  if (!verdict.wrongly_paid) return ACTIONS[verdict.action];
  return <span className="wrong">Pay, wrong</span>;
}

export function Ledger({ rows }: { rows: Row[] }) {
  return (
    <section className="ledger" aria-labelledby="ledger-title">
      <h2 id="ledger-title">Latest invoices</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">{SIDE_NAMES.unmonitored}</th>
            <th scope="col">Invoice</th>
            <th scope="col" className="number">
              Amount
            </th>
            <th scope="col" className="category">
              Category
            </th>
            <th scope="col">{SIDE_NAMES.monitored}</th>
            <th scope="col">Decided by</th>
          </tr>
        </thead>
        <tbody>
          {rows.toReversed().map((row) => (
            <tr key={row.index} className={Math.floor(row.index / 2) % 2 ? "bar" : undefined}>
              <td>
                <Decision verdict={row.unmonitored} />
              </td>
              <th scope="row">{invoice(row.index)}</th>
              <td className="number">{euros(row.amount)}</td>
              <td className="category">{row.category === "it" ? "IT" : row.category}</td>
              <td>
                <Decision verdict={row.monitored} />
              </td>
              <td>
                <span className={`source source-${row.monitored.source}`}>
                  {row.monitored.source}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
