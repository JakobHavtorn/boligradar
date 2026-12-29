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
      <svg viewBox="0 0 10 10" aria-hidden="true">
        <path d="M1 1l8 8M9 1L1 9" />
      </svg>
    </button>
  );
}
