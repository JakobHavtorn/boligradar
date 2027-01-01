import type { Budget, Evaluation, Field, IfUnknown, LoanChoice, LoanDefaults, LoanType } from "../api";
import { formatDate, formatNumber } from "../format";
import { Chart, chartRange } from "./Chart";
import { IfUnknownChoice } from "./IfUnknownChoice";
import { NumberField } from "./NumberField";
import { Section } from "./Section";
import { texts } from "../texts";

interface Props {
  budget: Budget;
  defaults: LoanDefaults;
  fields: Map<string, Field>;
  evaluation: Evaluation | undefined;
  onChange: (budget: Budget) => void;
}

/** What the household can pay, in the same boxes as the limits. */
export function BudgetSection({ budget, defaults, fields, evaluation, onChange }: Props) {
  const setLoan = (changed: Partial<LoanChoice>) => {
    onChange({ ...budget, loan: { ...budget.loan, ...changed } });
  };
  const loan = budget.loan;
  const words = texts().loan;
  const type = loan.type ?? defaults.type;
  const rates = defaults.rates[type];
  const isOwnRate = loan.interest_rate !== null;
  const entered = isOwnRate ? loan.interest_rate_entered : rates?.entered;
  const termYears = loan.term_years ?? defaults.term_years;
  const interestOnlyYears = loan.interest_only_years ?? defaults.interest_only_years;
  const most = defaults.most_interest_only_years;
  return (
    <Section title="Budget" text="The loan is the price plus purchase costs, minus your cash.">
      <div className="boxes">
        <PlainBox
          label="We put in"
          value={budget.cash}
          unit="kr."
          step={25_000}
          high={4_000_000}
          emptyText="0"
          onChange={(cash) => {
            onChange({ ...budget, cash });
          }}
        />
        <BudgetLimit
          label="Loan at most"
          field={fields.get("loan")}
          value={budget.max_loan}
          evaluation={evaluation}
          ifUnknown={budget.if_unknown}
          onIfUnknown={(if_unknown) => {
            onChange({ ...budget, if_unknown });
          }}
          onChange={(max_loan) => {
            onChange({ ...budget, max_loan });
          }}
        />
        <BudgetLimit
          label="Per month at most"
          note={
            <label className="row">
              <input
                type="checkbox"
                checked={budget.counts_heating}
                onChange={(event) => {
                  onChange({ ...budget, counts_heating: event.target.checked });
                }}
              />
              Count heating
            </label>
          }
          field={fields.get("monthly_cost")}
          value={budget.max_monthly_cost}
          evaluation={evaluation}
          ifUnknown={budget.if_unknown}
          onIfUnknown={(if_unknown) => {
            onChange({ ...budget, if_unknown });
          }}
          onChange={(max_monthly_cost) => {
            onChange({ ...budget, max_monthly_cost });
          }}
        />
        <PlainBox
          label="Interest rate"
          value={loan.interest_rate ?? rates?.interest_rate ?? null}
          unit="%"
          step={0.1}
          high={10}
          onChange={(rate) => {
            setLoan({ interest_rate: rate, interest_rate_entered: rate === null ? null : today() });
          }}
        >
          <small>
            {isOwnRate ? words.enteredHere : sourceName(rates?.source)}
            {entered && `, ${formatDate(entered)}`}
            {rates &&
              `, ${words.bidrag(formatNumber(interestOnlyYears ? rates.interest_only_contribution_rate : rates.contribution_rate))}`}
          </small>
          {isOwnRate && (
            <button
              className="link"
              onClick={() => {
                setLoan({ interest_rate: null, interest_rate_entered: null });
              }}
            >
              {rates?.source === "example" ? words.useExample : words.useSettings}
            </button>
          )}
        </PlainBox>
        <PlainBox
          label="Loan term"
          value={termYears}
          unit="years"
          step={1}
          low={1}
          high={40}
          onChange={(years) => {
            setLoan({ term_years: years === null ? null : Math.min(40, Math.max(1, Math.round(years))) });
          }}
        >
          <label className="row">
            <small>Type</small>
            <select
              value={loan.type ?? defaults.type}
              onChange={(event) => {
                // An entered rate belongs to the type that it was entered for.
                setLoan({
                  type: event.target.value as LoanType,
                  interest_rate: null,
                  interest_rate_entered: null,
                });
              }}
            >
              {Object.entries(texts().loanTypes).map(([key, name]) => (
                <option key={key} value={key}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </PlainBox>
        <PlainBox
          label={words.interestOnly}
          value={interestOnlyYears}
          unit="years"
          step={1}
          high={most}
          emptyText={words.none}
          onChange={(years) => {
            setLoan({
              interest_only_years: years === null ? 0 : Math.min(most, Math.max(0, Math.round(years))),
            });
          }}
        >
          <small>{interestOnlyYears >= termYears ? words.fewerThanTerm : words.most(most)}</small>
          {interestOnlyYears > 0 && <small>{words.counts}</small>}
        </PlainBox>
        <PlainBox
          label="Tax value of interest"
          value={loan.tax_rate ?? defaults.tax_rate}
          unit="%"
          step={0.1}
          high={50}
          onChange={(tax_rate) => {
            setLoan({ tax_rate });
          }}
        >
          <small>
            8 points less above{" "}
            {defaults.tax_deduction === "couple" ? "100.000 kr. (couple)" : "50.000 kr. (one person)"} a year
          </small>
        </PlainBox>
      </div>
    </Section>
  );
}

interface PlainBoxProps {
  label: string;
  value: number | null;
  unit: string;
  step: number;
  low?: number;
  high: number;
  emptyText?: string;
  onChange: (value: number | null) => void;
  children?: React.ReactNode;
}

/** A value that no homes spread over, so its chart is a plain line. */
function PlainBox({ label, value, unit, step, low = 0, high, emptyText, onChange, children }: PlainBoxProps) {
  const change = (next: number | null) => {
    onChange(next === null ? null : Math.min(next, high * 10));
  };
  return (
    <div className="box" role="group" aria-label={label}>
      <div className="row">
        <b>{label}</b>
        <NumberField
          label={label}
          value={value}
          unit={unit}
          step={step}
          emptyText={emptyText}
          onChange={change}
        />
      </div>
      <Chart
        low={low}
        high={high}
        step={step}
        handles={[{ value: value ?? 0, at: "bottom", onMove: change }]}
      />
      <div className="row effect">{children}</div>
    </div>
  );
}

interface BudgetLimitProps {
  label: string;
  note?: React.ReactNode;
  field: Field | undefined;
  value: number | null;
  evaluation: Evaluation | undefined;
  ifUnknown: IfUnknown;
  onIfUnknown: (choice: IfUnknown) => void;
  onChange: (value: number | null) => void;
}

function BudgetLimit(props: BudgetLimitProps) {
  const { label, note, field, value, evaluation, ifUnknown, onIfUnknown, onChange } = props;
  if (!field) return null;
  const range = chartRange(field, evaluation?.distributions[field.key]);
  const effect = evaluation?.budget[field.key as "loan" | "monthly_cost"];
  return (
    <div className="box" role="group" aria-label={label}>
      <div className="row">
        <b>{label}</b>
        <NumberField
          label={label}
          value={value}
          unit="kr."
          step={field.step}
          emptyText="No limit"
          startAt={range.high}
          onChange={onChange}
        />
      </div>
      <Chart
        {...range}
        step={field.step}
        strength={(at) => (value === null || at <= value ? 1 : 0)}
        handles={[{ value, restsAt: "high", at: "bottom", onMove: onChange }]}
      />
      <div className="row effect">
        <small>Hides {effect?.ruled_out ?? 0}</small>
        {note}
        {effect !== undefined && effect.unknown > 0 && (
          <IfUnknownChoice count={effect.unknown} value={ifUnknown} onChange={onIfUnknown} />
        )}
      </div>
    </div>
  );
}

const today = () => new Date().toLocaleDateString("sv-SE");

/** Who gives a rate: the settings, the lender that the settings name, or nobody, for an example. */
const sourceName = (source: string | undefined) =>
  source === "example"
    ? texts().loan.example
    : !source || source === "settings"
      ? texts().loan.fromSettings
      : texts().loan.from(source);
