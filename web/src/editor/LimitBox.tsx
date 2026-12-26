import type { Distribution, Evaluation, Field, IfUnknown, Limit, Op } from "../api";
import { IF_UNKNOWN_NAMES, OP_NAMES } from "../format";
import { Chart, chartRange } from "./Chart";
import { NumberField } from "./NumberField";
import { RemoveButton } from "./RemoveButton";

interface Props {
  field: Field;
  limit: Limit;
  effect: Evaluation["limits"][number] | undefined;
  distribution: Distribution | undefined;
  onChange: (limit: Limit) => void;
  onRemove: () => void;
}

export function LimitBox({ field, limit, effect, distribution, onChange, onRemove }: Props) {
  return (
    <div className="box" role="group" aria-label={field.label}>
      <div className="row">
        <b>{field.label}</b>
        {field.operators.length > 1 && (
          <select
            aria-label={`${field.label}: rule`}
            value={limit.op}
            onChange={(event) => {
              onChange({ ...limit, op: event.target.value as Op });
            }}
          >
            {field.operators.map((op) => (
              <option key={op} value={op}>
                {OP_NAMES[op]}
              </option>
            ))}
          </select>
        )}
        {field.kind === "number" && <LimitNumber field={field} limit={limit} onChange={onChange} />}
        <RemoveButton label={`Remove the limit on ${field.label}`} onRemove={onRemove} />
      </div>
      {field.kind === "number" && (
        <LimitChart field={field} limit={limit} distribution={distribution} onChange={onChange} />
      )}
      {field.kind === "category" && (
        <Options field={field} limit={limit} distribution={distribution} onChange={onChange} />
      )}
      {field.kind === "yes_no" && (
        <div className="row">
          {[true, false].map((value) => (
            <button
              key={String(value)}
              aria-pressed={limit.value === value}
              onClick={() => {
                onChange({ ...limit, value: limit.value === value ? null : value });
              }}
            >
              {value ? "Yes" : "No"}
            </button>
          ))}
        </div>
      )}
      <div className="row effect">
        <small>Hides {effect?.ruled_out ?? 0}</small>
        {effect !== undefined && effect.unknown > 0 && (
          <label className="row">
            <small>{effect.unknown} not known:</small>
            <select
              value={limit.if_unknown}
              onChange={(event) => {
                onChange({ ...limit, if_unknown: event.target.value as IfUnknown });
              }}
            >
              {Object.entries(IF_UNKNOWN_NAMES).map(([key, name]) => (
                <option key={key} value={key}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
    </div>
  );
}

type PartProps = Pick<Props, "field" | "limit" | "onChange">;

const numberOf = (limit: Limit) => (typeof limit.value === "number" ? limit.value : null);

function LimitNumber({ field, limit, onChange }: PartProps) {
  return (
    <NumberField
      label={`${field.label} ${OP_NAMES[limit.op]}`}
      value={numberOf(limit)}
      unit={field.unit}
      step={field.step}
      emptyText="No limit"
      startAt={limit.op === ">=" ? field.low : field.high}
      onChange={(value) => {
        onChange({ ...limit, value });
      }}
    />
  );
}

function LimitChart({ field, limit, distribution, onChange }: PartProps & Pick<Props, "distribution">) {
  const range = chartRange(field, distribution);
  const wanted = numberOf(limit);
  const barWidth = (range.high - range.low) / (range.counts.length || 1);
  const isInside = (value: number) => {
    if (wanted === null) return true;
    if (limit.op === "<=") return value <= wanted;
    if (limit.op === ">=") return value >= wanted;
    return Math.abs(value - wanted) <= barWidth / 2;
  };
  return (
    <Chart
      {...range}
      step={field.step}
      strength={(value) => (isInside(value) ? 1 : 0)}
      handles={[
        {
          value: wanted,
          restsAt: limit.op === ">=" ? "low" : "high",
          at: "bottom",
          onMove: (value) => {
            onChange({ ...limit, value });
          },
        },
      ]}
    />
  );
}

function Options({ field, limit, distribution, onChange }: PartProps & Pick<Props, "distribution">) {
  const chosen = Array.isArray(limit.value) ? limit.value : [];
  return (
    <div className="row options">
      {field.options.map((option, index) => (
        <button
          key={option}
          aria-pressed={chosen.includes(option)}
          onClick={() => {
            const next = field.options.filter((one) => chosen.includes(one) !== (one === option));
            onChange({ ...limit, value: next });
          }}
        >
          {option} <small>{distribution?.counts[index] ?? 0}</small>
        </button>
      ))}
    </div>
  );
}
