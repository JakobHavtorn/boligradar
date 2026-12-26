import { Choice } from "../Choice";

interface Props {
  /** What the weight belongs to. */
  of: string;
  value: number;
  onChange: (weight: number) => void;
}

/** A weight from 1 to 5, as filled dots. */
export const WeightDots = ({ of, value, onChange }: Props) => (
  <Choice
    className="dots"
    label={`Weight of ${of}`}
    value={value}
    onChange={onChange}
    options={[1, 2, 3, 4, 5].map((weight) => ({
      value: weight,
      label: `${weight} of 5`,
      content: <i />,
      isFilled: weight <= value,
    }))}
  />
);
