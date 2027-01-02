import type { Distribution, Field, Wish } from "../api";
import { leastOf } from "../format";
import { asNumberWish, asRangeWish, pointsAt, pointsLine } from "../wishes";
import { Chart, chartRange, type Handle } from "./Chart";
import { FieldNote } from "./FieldNote";
import { NumberField } from "./NumberField";
import { doesNotApply } from "./notApplicable";
import { OptionShares } from "./OptionShares";
import { RemoveButton } from "./RemoveButton";
import { WeightDots } from "./WeightDots";
import { YesNoButtons } from "./YesNoButtons";
import { texts, write } from "../texts";

interface Props {
  field: Field;
  wish: Wish;
  distribution: Distribution | undefined;
  onChange: (wish: Wish) => void;
  onRemove: () => void;
}

export function WishBox({ field, wish, distribution, onChange, onRemove }: Props) {
  const said = texts().editor.wishes;
  return (
    <div className="box" role="group" aria-label={said.wish(write(field.label))}>
      <div className="row">
        <b>{write(field.label)}</b>
        <small>
          {[distribution?.unknown && said.notKnown(distribution.unknown), doesNotApply(distribution)]
            .filter(Boolean)
            .join(", ")}
        </small>
        <span className="end">
          <WeightDots
            of={write(field.label)}
            value={wish.weight}
            onChange={(weight) => {
              onChange({ ...wish, weight });
            }}
          />
          <RemoveButton label={said.remove(write(field.label))} onRemove={onRemove} />
        </span>
      </div>
      <FieldNote field={field} />
      {field.kind === "number" && (
        <NumberWish field={field} wish={wish} distribution={distribution} onChange={onChange} />
      )}
      {field.kind === "category" && (
        <OptionShares field={field} wish={wish} counts={distribution?.counts} onChange={onChange} />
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
              label={texts().editor.wishes.endLabel(write(field.label), name)}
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
          {isRange ? texts().editor.wishes.useBest : texts().editor.wishes.useRange}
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
    name: texts().editor.wishes.fullPoints,
    value: wish.ideal ?? 0,
    set: (ideal) => {
      onChange({ ...wish, ideal });
    },
  },
  {
    name: texts().editor.wishes.noPoints,
    value: wish.worst ?? 0,
    isHollow: true,
    set: (worst) => {
      onChange({ ...wish, worst });
    },
  },
];

/** The two ends push each other, so that the lower one stays the lower one. An own `zero` no longer fits then. */
const rangeEnds = (wish: Wish, onChange: Props["onChange"]): End[] => {
  const said = texts().editor.wishes;
  const [low, high] = wish.good ?? [0, 0];
  return [
    {
      name: said.goodFrom,
      value: low,
      set: (value) => {
        onChange({ ...wish, good: [value, Math.max(value, high)], zero: null });
      },
    },
    {
      name: said.goodTo,
      value: high,
      set: (value) => {
        onChange({ ...wish, good: [Math.min(value, low), value], zero: null });
      },
    },
  ];
};
