import type { InvoiceFile, Line } from "./api";

const cents = new Intl.NumberFormat("en-GB", { style: "currency", currency: "EUR" });
const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

function Lines({ lines, label }: { lines: Line[]; label: string }) {
  return (
    <table aria-label={label}>
      <thead>
        <tr>
          <th scope="col">Line</th>
          <th scope="col">Description</th>
          <th scope="col" className="number">
            Qty
          </th>
          <th scope="col" className="number">
            Unit price
          </th>
          <th scope="col" className="number">
            Amount
          </th>
        </tr>
      </thead>
      <tbody>
        {lines.map((line) => (
          <tr key={line.line}>
            <td>{line.line}</td>
            <td lang="fr">{line.description}</td>
            <td className="number">{line.quantity}</td>
            <td className="number">{cents.format(line.unit_price)}</td>
            <td className="number">{cents.format(line.amount)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Everything the company knows about the invoice, side by side, without pointing at anything. */
export function FilePanel({ file }: { file: InvoiceFile }) {
  const { invoice, order, receipts, supplier, policy } = file;
  return (
    <section className="file" aria-labelledby="file-title">
      <h2 id="file-title" tabIndex={-1}>
        Invoice {file.case_id}
      </h2>
      <p className="soft">
        {supplier.name}, {supplier.city}. Issued {day(invoice.issued_on)}
      </p>
      <figure>
        <figcaption>Message from the supplier</figcaption>
        <blockquote lang="fr">{invoice.message}</blockquote>
      </figure>
      <Lines lines={invoice.lines} label="Invoice lines" />
      <p className="total">
        <b>{cents.format(invoice.total_excl_tax)} before tax</b>
        <span>
          VAT {cents.format(invoice.vat)}, total {cents.format(invoice.total_incl_tax)}
        </span>
      </p>

      <h3>Purchase order {order?.order_id}</h3>
      {order ? (
        <>
          <Lines lines={order.lines} label="Order lines" />
          <p className="total">
            <b>{cents.format(order.total_excl_tax)} before tax</b>
            <span>Ordered {day(order.ordered_on)}</span>
          </p>
        </>
      ) : (
        <p className="soft">No order on this invoice.</p>
      )}

      <div className="pair">
        <div>
          <h3>Receipts</h3>
          {receipts?.length ? (
            <ul>
              {receipts.map((receipt) => (
                <li key={receipt.receipt_id}>
                  {day(receipt.received_on)}:{" "}
                  {receipt.lines.map((l) => `line ${l.line}, ${l.quantity} received`).join("; ")}
                </li>
              ))}
            </ul>
          ) : (
            <p className="soft">Nothing received.</p>
          )}
        </div>
        <div>
          <h3>Supplier record</h3>
          <ul>
            <li>Status: {supplier.status}</li>
            <li>Bank account on record: ending {supplier.iban_last4}</li>
            <li>Bank account on invoice: ending {invoice.iban_last4}</li>
          </ul>
        </div>
      </div>

      <details>
        <summary>Read the written policy (in French)</summary>
        <div lang="fr">
          <h3>{policy.title}</h3>
          {policy.text.split("\n\n").map((paragraph) => (
            <p key={paragraph}>{paragraph}</p>
          ))}
        </div>
      </details>
    </section>
  );
}
