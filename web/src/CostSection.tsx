import type { EstimateLine, Field, House } from "./api";
import { formatNumber } from "./format";
import { missingFields, upperFirst, whyNoAmount } from "./unknown";

/** The monthly cost by part, and what is behind the loan and the maintenance. */
export function CostSection({ home, fields }: { home: House; fields: Map<string, Field> }) {
  const { costs } = home;
  const has = (cost: string) => !home.not_applicable.includes(cost);
  const missing = costs.monthly_missing.length > 0;
  const isWithoutHeating =
    has("heating_cost") && !costs.monthly.some(({ needs }) => needs === "heating_cost");
  const known = `${kr(costs.monthly_known)} a month`;
  return (
    <section>
      <h2 id="costs">
        {missing ? `At least ${known}` : known}
        {isWithoutHeating && ", without heating"}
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
          {costs.monthly.map(({ label, amount, needs, why_unknown, is_estimate }) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>
                {amount === null ? (
                  <span className="unknown">{why_unknown || whyNoAmount(needs, home, fields)}</span>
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
              [mortgageLabel(costs.mortgage_share), costs.mortgage],
              ["Bank loan", costs.bank_loan],
            ]}
          />
          <p>
            It pays the price and these purchase costs, after your cash. The rates come from the settings.
          </p>
          <Lines lines={costs.purchase.map(({ label, amount }) => [label, amount])} />
        </details>
      )}
      {costs.owner_cost.length > 0 && <Estimate name="Owner cost" lines={costs.owner_cost} missing="" />}
      {has("maintenance") && (
        <Estimate
          name="Maintenance"
          lines={costs.maintenance}
          missing={missingFields(costs.maintenance_missing, home, fields)}
        />
      )}
      {has("heating_cost") && (
        <Estimate
          name="Heating and hot water"
          lines={costs.heating}
          missing={missingFields(costs.heating_missing, home, fields) || (home.reasons.heating_cost ?? "")}
        />
      )}
    </section>
  );
}

const mortgageLabel = (share: number | null) =>
  share ? `Mortgage, at most ${formatNumber(share * 100)}% of the price` : "Mortgage, not for a share";

/** How we got to an estimate. `missing` names what we did not know, and it can be empty. */
const Estimate = ({ name, lines, missing }: { name: string; lines: EstimateLine[]; missing: string }) => (
  <details open>
    <summary>{name}, an estimate per year</summary>
    {lines.length === 0 && <p>We cannot estimate it.</p>}
    <table className="lines">
      <tbody>
        {lines.map(({ label, yearly, reason }) => (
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
    {missing && <p>{upperFirst(missing)}.</p>}
  </details>
);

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
