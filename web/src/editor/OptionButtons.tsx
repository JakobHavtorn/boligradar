interface Props {
  options: string[];
  /** Homes with each option. */
  counts: number[] | undefined;
  chosen: string[];
  onChange: (chosen: string[]) => void;
}

/** The values of a category, to switch on and off. */
export const OptionButtons = ({ options, counts, chosen, onChange }: Props) => (
  <div className="row options">
    {options.map((option, index) => (
      <button
        key={option}
        aria-pressed={chosen.includes(option)}
        onClick={() => {
          onChange(options.filter((one) => chosen.includes(one) !== (one === option)));
        }}
      >
        {option} <small>{counts?.[index] ?? 0}</small>
      </button>
    ))}
  </div>
);
