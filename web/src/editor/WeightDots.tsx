import { Choice } from "../Choice";
import { texts } from "../texts";

interface Props {
  /** What the weight belongs to. */
  of: string;
  value: number;
  onChange: (weight: number) => void;
}

/** A weight from 1 to 5, as filled dots. */
export const WeightDots = ({ of, value, onChange }: Props) => {
  const said = texts().editor.wishes;
  return (
    <Choice
      className="dots"
      label={said.weightOf(of)}
      value={value}
      onChange={onChange}
      options={[1, 2, 3, 4, 5].map((weight) => ({
        value: weight,
        label: said.ofFive(weight),
        content: <i />,
        isFilled: weight <= value,
      }))}
    />
  );
};
