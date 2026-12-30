import { X } from "lucide-react";

export function RemoveButton({ label, onRemove }: { label: string; onRemove: () => void }) {
  return (
    <button
      // In a form, Enter would press the first button that has no type.
      type="button"
      className="remove"
      aria-label={label}
      title={label}
      onClick={onRemove}
    >
      <X />
    </button>
  );
}
