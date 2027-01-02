import type { Distribution, Field, Limit, LimitEffect, Op } from "../api";
import { leastOf } from "../format";
import { Chart, chartRange } from "./Chart";
import { IfUnknownChoice } from "./IfUnknownChoice";
import { FieldNote } from "./FieldNote";
import { NumberField } from "./NumberField";
import { OptionButtons } from "./OptionButtons";
import { doesNotApply } from "./notApplicable";
import { RemoveButton } from "./RemoveButton";
import { YesNoButtons } from "./YesNoButtons";
import { texts, write } from "../texts";

interface Props {
  field: Field;
  limit: Limit;
  effect: LimitEffect | undefined;
  distribution: Distribution | undefined;
  onChange: (limit: Limit) => void;
  onRemove: () => void;
}

export function LimitBox({ field, limit, effect, distribution, onChange, onRemove }: Props) {
  const said = texts().editor.limit;
  return (
    <div className="box" role="group" aria-label={write(field.label)}>
      <div className="row">
        <b>{write(field.label)}</b>
        {field.operators.length > 1 && (
          <select
            aria-label={said.rule(write(field.label))}
            value={limit.op}
            onChange={(event) => {
              onChange({ ...limit, op: event.target.value as Op });
            }}
          >
            {field.operators.map((op) => (
              <option key={op} value={op}>
                {texts().ops[op]}
              </option>
            ))}
          </select>
        )}
        {field.kind === "number" && <LimitNumber field={field} limit={limit} onChange={onChange} />}
        <RemoveButton label={said.remove(write(field.label))} onRemove={onRemove} />
      </div>
      <FieldNote field={field} />
      {field.kind === "number" && (
        <LimitChart field={field} limit={limit} distribution={distribution} onChange={onChange} />
      )}
      {field.kind === "category" && (
        <OptionButtons
          options={field.options}
          counts={distribution?.counts}
          chosen={Array.isArray(limit.value) ? limit.value : []}
          onChange={(value) => {
            onChange({ ...limit, value });
          }}
        />
      )}
      {field.kind === "yes_no" && (
        <YesNoButtons
          chosen={limit.value}
          counts={distribution?.counts}
          onChange={(value) => {
            onChange({ ...limit, value });
          }}
        />
      )}
      <div className="row effect">
        <small>
          {[`Hides ${effect?.ruled_out ?? 0}`, doesNotApply(distribution)].filter(Boolean).join(", ")}
        </small>
        {effect !== undefined && effect.unknown > 0 && (
          <IfUnknownChoice
            count={effect.unknown}
            value={limit.if_unknown}
            onChange={(if_unknown) => {
              onChange({ ...limit, if_unknown });
            }}
          />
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
      label={`${write(field.label)} ${texts().ops[limit.op]}`}
      value={numberOf(limit)}
      unit={field.unit}
      step={field.step}
      least={leastOf(field)}
      emptyText={texts().editor.limit.noLimit}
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
