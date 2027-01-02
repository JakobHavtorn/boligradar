import { texts } from "../texts";

interface Props {
  chosen: unknown;
  /** Homes with "no" and with "yes". */
  counts: number[] | undefined;
  /** `null` when the user takes the choice back. */
  onChange: (value: boolean | null) => void;
}

/** The choice for a field that is yes or no. */
export const YesNoButtons = ({ chosen, counts, onChange }: Props) => {
  const { yes, no } = texts();
  return (
    <div className="row">
      {[true, false].map((value) => (
        <button
          key={String(value)}
          aria-pressed={chosen === value}
          onClick={() => {
            onChange(chosen === value ? null : value);
          }}
        >
          {value ? yes : no} <small>{counts?.[Number(value)] ?? 0}</small>
        </button>
      ))}
    </div>
  );
};
