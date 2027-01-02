import type { ReactNode } from "react";
import { write } from "./texts";

import type { Field, House } from "./api";
import { monthlyTotal } from "./CostSection";
import { FieldValue } from "./FieldValue";
import { Origin } from "./Origin";
import { OtherValues } from "./OtherValues";
import { RegisterDiffers } from "./RegisterDiffers";
import { texts } from "./texts";
import { upperFirst } from "./unknown";

/** The facts that a person looks for first. They stand under the photos, and nowhere else on the page. */
export const KEY_FACTS = [
  "price",
  "price_per_m2",
  "plot_price_per_m2",
  "living_area",
  "rooms",
  "plot_size",
  "build_year",
  "energy_label",
  "days_on_market",
];

export function KeyFacts({ house, fields }: { house: House; fields: Map<string, Field> }) {
  const [price, ...others] = KEY_FACTS.flatMap((key) => {
    const field = fields.get(key);
    return field && !house.not_applicable.includes(key) ? [field] : [];
  });
  const show = (field: Field) => (
    <KeyFact key={field.key} name={write(field.label)} help={<Origin field={field} house={house} />}>
      <FieldValue field={field} home={house} isInWords />
      <OtherValues field={field} house={house} />
      <RegisterDiffers field={field} house={house} />
    </KeyFact>
  );
  return (
    <dl className="key-facts">
      {price && show(price)}
      <KeyFact name={texts().home.keyFacts.aMonth}>
        <a href="#costs">{upperFirst(monthlyTotal(house))}</a>
      </KeyFact>
      {others.map(show)}
    </dl>
  );
}

const KeyFact = ({ name, help, children }: { name: string; help?: ReactNode; children: ReactNode }) => (
  <div>
    <dt>
      {name}
      {help}
    </dt>
    <dd>{children}</dd>
  </div>
);
