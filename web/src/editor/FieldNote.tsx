import type { Field } from "../api";
import { texts, write } from "../texts";

/** What the user must know to choose a number for this field. */
export function FieldNote({ field }: { field: Field }) {
  const said = texts().editor.fieldNote;
  const note = field.compared_with ? said.belowZero : write(field.note);
  if (field.accuracy.length === 0) return note ? <small>{note}</small> : null;
  return (
    <small>
      {note && `${note} `}
      {said.measured(field.accuracy.map(write).join(", and "))}
      {field.is_uncertain && said.uncertain}
    </small>
  );
}
