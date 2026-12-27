import type { Distribution, Field, Op, Wish } from "../api";
import { leastOf, OP_NAMES } from "../format";
import { asNumberWish, asRangeWish, pointsAt, pointsLine } from "../wishes";
import { Chart, chartRange, type Handle } from "./Chart";
import { NumberField } from "./NumberField";
import { OptionButtons } from "./OptionButtons";
import { doesNotApply } from "./notApplicable";
import { RemoveButton } from "./RemoveButton";
import { WeightDots } from "./WeightDots";
import { YesNoButtons } from "./YesNoButtons";

interface Props {
  field: Field;
  wish: Wish;
  distribution: Distribution | undefined;
  onChange: (wish: Wish) => void;
  onRemove: () => void;
}

export function WishBox({ field, wish, distribution, onChange, onRemove }: Props) {
  return (
    <div className="box" role="group" aria-label={`Wish: ${field.label}`}>
      <div className="row">
        <b>{field.label}</b>
        <small>
          {[distribution?.unknown && `${distribution.unknown} not known`, doesNotApply(distribution)]
            .filter(Boolean)
            .join(", ")}
        </small>
        <span className="end">
          <WeightDots
            of={field.label}
            value={wish.weight}
            onChange={(weight) => {
              onChange({ ...wish, weight });
            }}
          />
          <RemoveButton label={`Remove the wish for ${field.label}`} onRemove={onRemove} />
        </span>
      </div>
      {field.compared_with && <small>Below zero, the home costs less per m² than the others.</small>}
      {field.kind === "number" && (
        <NumberWish field={field} wish={wish} distribution={distribution} onChange={onChange} />
      )}
      {field.kind === "category" && (
        <>
          <select
            aria-label={`${field.label}: rule`}
            value={wish.op}
            onChange={(event) => {
              onChange({ ...wish, op: event.target.value as Op });
            }}
          >
            {field.operators.map((op) => (
              <option key={op} value={op}>
                {OP_NAMES[op]}
              </option>
            ))}
          </select>
          <OptionButtons
            options={field.options}
            counts={distribution?.counts}
            chosen={Array.isArray(wish.value) ? wish.value : []}
            onChange={(value) => {
              onChange({ ...wish, value });
            }}
          />
        </>
      )}
      {field.kind === "yes_no" && (
        <YesNoButtons
          chosen={wish.value}
          counts={distribution?.counts}
          onChange={(value) => {
            onChange({ ...wish, value });
          }}
        />
      )}
    </div>
  );
}

function NumberWish({ field, wish, distribution, onChange }: Omit<Props, "onRemove">) {
  const range = chartRange(field, distribution);
  const isRange = wish.good !== null;
  const ends = isRange ? rangeEnds(wish, onChange) : numberEnds(wish, onChange);
  return (
    <>
      <Chart
        {...range}
        step={field.step}
        strength={(value) => pointsAt(wish, value)}
        line={pointsLine(wish, range.low, range.high)}
        handles={ends.map(({ value, isHollow, set }): Handle => ({
          value,
          at: isHollow ? "bottom" : "top",
          hollow: isHollow,
          onMove: (moved) => {
            if (moved !== null) set(moved);
          },
        }))}
      />
      <div className="row ends">
        {ends.map(({ name, value, isHollow, set }) => (
          <span className="end-value" key={name}>
            <i className={isHollow ? "mark hollow" : "mark"} />
            {name}
            <NumberField
              label={`${field.label}: ${name.toLowerCase()}`}
              value={value}
              unit={field.unit}
              step={field.step}
              least={leastOf(field)}
              onChange={(typed) => {
                if (typed !== null) set(typed);
              }}
            />
          </span>
        ))}
        <button
          className="link"
          onClick={() => {
            onChange({ ...wish, ...(isRange ? asNumberWish(field) : asRangeWish(field)) });
          }}
        >
          {isRange ? "Use a best value" : "Use a good range"}
        </button>
      </div>
    </>
  );
}

interface End {
  name: string;
  value: number;
  isHollow?: boolean;
  set: (value: number) => void;
}

const numberEnds = (wish: Wish, onChange: Props["onChange"]): End[] => [
  {
    name: "Full points",
    value: wish.ideal ?? 0,
    set: (ideal) => {
      onChange({ ...wish, ideal });
    },
  },
  {
    name: "No points",
    value: wish.worst ?? 0,
    isHollow: true,
    set: (worst) => {
      onChange({ ...wish, worst });
    },
  },
];

/** The two ends push each other, so that the lower one stays the lower one. An own `zero` no longer fits then. */
const rangeEnds = (wish: Wish, onChange: Props["onChange"]): End[] => {
  const [low, high] = wish.good ?? [0, 0];
  return [
    {
      name: "Good from",
      value: low,
      set: (value) => {
        onChange({ ...wish, good: [value, Math.max(value, high)], zero: null });
      },
    },
    {
      name: "Good to",
      value: high,
      set: (value) => {
        onChange({ ...wish, good: [Math.min(value, low), value], zero: null });
      },
    },
  ];
};
