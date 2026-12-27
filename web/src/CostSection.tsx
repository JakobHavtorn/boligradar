import type { Field, House } from "./api";
import { formatNumber } from "./format";
import { missingFields, readState, upperFirst } from "./unknown";

/** The monthly cost by part, and what is behind the loan and the maintenance. */
export function CostSection({ home, fields }: { home: House; fields: Map<string, Field> }) {
  const { costs } = home;
  const missing = costs.monthly_missing.length > 0;
  const known = `${kr(costs.monthly_known)} a month`;
  return (
    <section>
      <h2>
        {missing ? `At least ${known}` : known}
        {costs.not_counted.length > 0 && `, without ${costs.not_counted.join(" and ")}`}
      </h2>
      <div className="stack" aria-hidden="true">
        {costs.monthly.map(({ label, amount }) => (
          <i
            key={label}
            className={amount === null ? "hatched" : undefined}
            style={{ flexGrow: amount ?? costs.monthly_known * 0.1 }}
          />
        ))}
      </div>
      <table className="lines">
        <tbody>
          {costs.monthly.map(({ label, amount, needs, is_estimate }) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>
                {amount === null ? (
                  <span className="unknown">{readState(home, needs ?? "")}</span>
                ) : (
                  <span className={is_estimate ? "estimate" : undefined}>{kr(amount)}</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {costs.remarks.length > 0 && (
        <dl className="remarks">
          {costs.remarks.map(({ label, text, quotes }) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                {text}
                {quotes.map((quote) => (
                  <q key={quote} lang="da">
                    {quote}
                  </q>
                ))}
              </dd>
            </div>
          ))}
        </dl>
      )}
      {costs.loan !== null && (
        <details>
          <summary>The loan of {kr(costs.loan)}</summary>
          <Lines
            lines={[
              ["Mortgage", costs.mortgage],
              ["Bank loan", costs.bank_loan],
            ]}
          />
          <p>
            It pays the price and these purchase costs, after your cash. The rates come from the settings.
          </p>
          <Lines lines={costs.purchase.map(({ label, amount }) => [label, amount])} />
        </details>
      )}
      <details open>
        <summary>Maintenance, an estimate per year</summary>
        {costs.maintenance.length === 0 && <p>We cannot estimate it.</p>}
        <table className="lines">
          <tbody>
            {costs.maintenance.map(({ label, yearly, reason }) => (
              <tr key={label}>
                <th scope="row">
                  {label}
                  <small>{reason}</small>
                </th>
                <td>
                  <span className="estimate">{kr(yearly)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {costs.maintenance_missing.length > 0 && (
          <p>{upperFirst(missingFields(costs.maintenance_missing, home, fields))}.</p>
        )}
      </details>
    </section>
  );
}

const Lines = ({ lines }: { lines: [label: string, amount: number | null][] }) => (
  <table className="lines">
    <tbody>
      {lines.map(([label, amount]) => (
        <tr key={label}>
          <th scope="row">{label}</th>
          <td>{kr(amount ?? 0)}</td>
        </tr>
      ))}
    </tbody>
  </table>
);

const kr = (amount: number) => `${formatNumber(Math.round(amount))} kr.`;
