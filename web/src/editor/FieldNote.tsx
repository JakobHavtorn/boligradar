import type { Field } from "../api";

/** What the user must know to choose a number for this field. */
export function FieldNote({ field }: { field: Field }) {
  const note = field.compared_with ? "Below zero, the home costs less per m² than the others." : field.note;
  return note ? <small>{note}</small> : null;
}
