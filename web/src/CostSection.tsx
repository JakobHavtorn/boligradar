import type { ReactNode } from "react";

import type { Amount, EstimateLine, Field, House } from "./api";
import { FieldValue } from "./FieldValue";
import { formatDate, formatNumber } from "./format";
import { texts, write } from "./texts";
import { Help } from "./Help";
import { KEY_FACTS } from "./KeyFacts";
import { MoreLine } from "./MoreLine";
import { Origin } from "./Origin";
import { OtherValues } from "./OtherValues";
import { missingFields, upperFirst, whyNoAmount } from "./unknown";

interface Props {
  home: House;
  fields: Map<string, Field>;
}

/** The monthly cost by part. Each part opens to show what is behind it. */
export function CostSection({ home, fields }: Props) {
  const { costs } = home;
  const isWithoutHeating =
    !home.not_applicable.includes("heating_cost") &&
    !costs.monthly.some(({ needs }) => needs === "heating_cost");
  return (
    <section aria-labelledby="monthly">
      <h3 id="monthly">
        {upperFirst(monthlyTotal(home))} {texts().home.costs.aMonth}
        {isWithoutHeating && texts().home.costs.withoutHeating}
      </h3>
      <div className="stack" aria-hidden="true">
        {costs.monthly.map((part) => (
          <i
            key={part.label.key}
            className={part.amount === null ? "hatched" : undefined}
            style={{ flexGrow: part.amount ?? costs.monthly_known * 0.1 }}
          />
        ))}
      </div>
      <div>
        {costs.monthly.map((part) => (
          <CostPart key={part.label.key} part={part} home={home} fields={fields} />
        ))}
      </div>
      <Remarks remarks={costs.remarks} />
      <OtherAmounts home={home} fields={fields} />
    </section>
  );
}

/** Such as "at least 14.000 kr.", when a part is unknown. */
export const monthlyTotal = ({ costs }: House) =>
  costs.monthly_missing.length > 0
    ? texts().home.costs.atLeast(kr(costs.monthly_known))
    : kr(costs.monthly_known);

function CostPart({ part, home, fields }: Props & { part: Amount }) {
  const field = part.needs === "owner_cost" ? fields.get(part.needs) : undefined;
  const isStated = field !== undefined && !part.is_estimate;
  const { details, missing } = behind(part, home, fields);
  return (
    <>
      <MoreLine
        name={
          <>
            {write(part.label)}
            {isStated && <Origin field={field} house={home} />}
          </>
        }
        value={
          part.amount === null ? (
            <span className="unknown">{whyNoAmount(part, home)}</span>
          ) : (
            <span className={part.is_estimate ? "estimate" : undefined}>{kr(part.amount)}</span>
          )
        }
      >
        {details}
      </MoreLine>
      {isStated && <OtherValues field={field} house={home} />}
      {missing && part.amount !== null && <small className="unknown">{upperFirst(missing)}.</small>}
    </>
  );
}

/** What an amount of a month consists of, and the names of what we did not know for it. */
function behind(
  { needs, amount }: Amount,
  home: House,
  fields: Map<string, Field>,
): { details: ReactNode; missing: string } {
  const { costs } = home;
  const lines = (all: EstimateLine[], names: string[] = []) => ({
    details: all.length > 0 && <Estimate lines={all} />,
    missing: missingFields(names, home, fields),
  });
  switch (needs) {
    case "price":
      return { details: amount !== null && costs.loan !== null && <Loan costs={costs} />, missing: "" };
    case "owner_cost":
      return lines(costs.owner_cost);
    case "living_area":
      return lines(costs.maintenance, costs.maintenance_missing);
    case "heating_cost":
      return lines(costs.heating, costs.heating_missing);
    default:
      return lines([]);
  }
}

function Loan({ costs }: { costs: House["costs"] }) {
  const words = texts().loan;
  const home = texts().home.costs;
  const { terms, payment, payment_after: after, payment_changes_in: changesIn } = costs;
  const payments: [string, number | null][] =
    after !== null && changesIn !== null
      ? [
          [words.paymentDuring(terms.interest_only_years), payment],
          [words.paymentAfter(changesIn), after],
        ]
      : [[words.payment, payment]];
  return (
    <>
      <Lines
        lines={[
          [home.theLoan, costs.loan],
          [mortgageLabel(costs.mortgage_share), costs.mortgage],
          [home.bankLoan, costs.bank_loan],
          ...payments,
        ]}
      />
      <p>
        {`${texts().loanTypes[terms.type]}, ${formatNumber(terms.rates.interest_rate)}%, ${home.years(terms.term_years)}. `}
        {rateOrigin(terms.rates)}
        {after !== null && ` ${words.counts}`}
      </p>
      <p>{home.paysPrice}</p>
      <Lines lines={costs.purchase.map((one) => [write(one.label), one.amount])} />
    </>
  );
}

/** Who gave the interest rate, and when. */
function rateOrigin({ source, entered }: House["costs"]["terms"]["rates"]) {
  const words = texts().loan;
  const who =
    {
      search: words.fromSearch,
      settings: words.fromSettings,
      example: words.example,
    }[source] ?? words.from(source);
  return entered ? `${who}, ${formatDate(entered)}.` : `${who}.`;
}

/** How we got to an estimate. */
const Estimate = ({ lines }: { lines: EstimateLine[] }) => (
  <table className="lines">
    <caption>{texts().home.costs.estimatePerYear}</caption>
    <tbody>
      {lines.map(({ label, yearly, reason }) => (
        <tr key={label.key}>
          <th scope="row">
            {write(label)}
            {reason.key !== "empty" && <Help of={write(label)}>{write(reason)}</Help>}
          </th>
          <td>
            <span className="estimate">{kr(yearly)}</span>
          </td>
        </tr>
      ))}
    </tbody>
  </table>
);

function Remarks({ remarks }: { remarks: House["costs"]["remarks"] }) {
  if (remarks.length === 0) return null;
  return (
    <dl className="remarks">
      {remarks.map(({ label, text, quotes }) => (
        <div key={label.key}>
          <dt>{write(label)}</dt>
          <dd>
            {write(text)}
            {quotes.map((quote) => (
              <q key={quote} lang="da">
                {quote}
              </q>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}

// These stand in the parts of the monthly cost.
const IN_THE_PARTS = ["monthly_cost", "loan", "owner_cost", "maintenance", "heating_cost"];

/** The other amounts that only some homes have, such as the technical price of a cooperative home. */
function OtherAmounts({ home, fields }: Props) {
  const others = [...fields.values()].filter(
    ({ key, group, compared_with: basis }) =>
      group === "costs" &&
      !basis &&
      !home.not_applicable.includes(key) &&
      ![...KEY_FACTS, ...IN_THE_PARTS].includes(key),
  );
  if (others.length === 0) return null;
  return (
    <table className="lines">
      <tbody>
        {others.map((field) => (
          <tr key={field.key}>
            <th scope="row">
              {write(field.label)}
              <Origin field={field} house={home} />
            </th>
            <td>
              <FieldValue field={field} home={home} isInWords />
              <OtherValues field={field} house={home} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const mortgageLabel = (share: number | null) => {
  const words = texts().home.costs;
  return share ? words.mortgageAtMost(`${formatNumber(share * 100)}`) : words.mortgageNoShare;
};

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
