import type { Field, Wish } from "../api";
import { texts, write } from "../texts";
import { shareOf, withShare } from "../wishes";

interface Props {
  field: Field;
  wish: Wish;
  /** Homes with each option. */
  counts: number[] | undefined;
  onChange: (wish: Wish) => void;
}

/** The part of the points that each option of a category gives. */
export const OptionShares = ({ field, wish, counts, onChange }: Props) => {
  const said = texts().editor;
  return (
    <div className="option-shares">
      {field.options.map((option, index) => {
        const share = shareOf(wish, option);
        return (
          <label key={option}>
            <span>
              {option} <small>{counts?.[index] ?? 0}</small>
            </span>
            <input
              type="range"
              aria-label={`${write(field.label)}: ${option}`}
              aria-valuetext={said.shareOfPoints(share)}
              min={0}
              max={100}
              step={10}
              value={share}
              onChange={(event) => {
                onChange(withShare(wish, field.options, option, Number(event.target.value)));
              }}
            />
            <output>{said.perCent(share)}</output>
          </label>
        );
      })}
    </div>
  );
};
