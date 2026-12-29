import type { Field, House } from "./api";
import { Help } from "./Help";
import { formatDate } from "./format";
import { tellerOf } from "./OtherValues";

/** Where the value of a field comes from and since when, behind a small sign. */
export function Origin({ field, house }: { field: Field; house: House }) {
  const origin = originOf(field, house);
  if (!origin) return null;
  const facts = house.reading.texts.flatMap((text) => text.facts);
  const isFromText = house.from_model.includes(field.key) && !house.from_photo.includes(field.key);
  const quote = isFromText && facts.find(({ key }) => key === field.key)?.quote;
  return (
    <Help of={field.label}>
      {origin}
      {quote && <q lang="da">{quote}</q>}
    </Help>
  );
}

function originOf(field: Field, house: House): string {
  const { key } = field;
  const stated = house.stated[key]?.[0];
  if (stated?.source === null) return `You said this on ${formatDate(stated.since)}`;
  if (stated) return `${tellerOf(stated)}, read ${formatDate(stated.since)}`;
  if ((house.values[key] ?? null) === null) return "";
  if (house.from_photo.includes(key)) return "A model saw it in a photo. Sources has the photo";
  if (house.from_model.includes(key)) return "A model read it in the text";
  return field.is_estimate ? "Our estimate of today" : "Calculated today from the listing";
}
