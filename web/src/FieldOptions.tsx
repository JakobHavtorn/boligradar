import type { Field } from "./api";
import { byLabel } from "./format";

/** Fields as the options of a menu, in the order of the alphabet. */
export const FieldOptions = ({ fields }: { fields: Iterable<Field> }) =>
  byLabel(fields).map((field) => (
    <option key={field.key} value={field.key}>
      {field.label}
    </option>
  ));
