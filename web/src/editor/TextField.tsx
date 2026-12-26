import { useState } from "react";

interface Props {
  label: string;
  value: string;
  placeholder?: string;
  className?: string;
  isValid?: (text: string) => boolean;
  onChange: (text: string) => void;
}

/** A text that takes effect on Enter or when the user leaves the field. Invalid text stays, but has no effect. */
export function TextField({ label, value, placeholder, className, isValid = () => true, onChange }: Props) {
  const [typed, setTyped] = useState<string | null>(null);
  const [isWrong, setIsWrong] = useState(false);
  const finish = () => {
    if (typed === null) return;
    const text = typed.trim();
    const valid = isValid(text);
    setIsWrong(!valid);
    if (!valid) return;
    setTyped(null);
    if (text !== value) onChange(text);
  };
  return (
    <input
      type="text"
      className={className}
      aria-label={label}
      aria-invalid={isWrong}
      placeholder={placeholder}
      value={typed ?? value}
      onChange={(event) => {
        setTyped(event.target.value);
      }}
      onBlur={finish}
      onKeyDown={(event) => {
        if (event.key === "Enter") finish();
      }}
    />
  );
}
