import type { Field } from "./api";
import { compareText } from "./format";
import { write } from "./texts";

/** Fields as the options of a menu, in the order of the alphabet of the language of the page. */
export const FieldOptions = ({ fields }: { fields: Iterable<Field> }) =>
  [...fields]
    .sort((one, other) => compareText(write(one.label), write(other.label)))
    .map((field) => (
      <option key={field.key} value={field.key}>
        {write(field.label)}
      </option>
    ));
