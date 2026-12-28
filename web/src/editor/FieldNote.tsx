import type { Field } from "../api";

/** What the user must know to choose a number for this field. */
export function FieldNote({ field }: { field: Field }) {
  const note = field.compared_with ? "Below zero, the home costs less per m² than the others." : field.note;
  if (field.accuracy.length === 0) return note ? <small>{note}</small> : null;
  return (
    <small>
      {note} Measured: {field.accuracy.join(", and ")}.
      {field.is_uncertain && " A limit can hide a home by mistake."}
    </small>
  );
}
