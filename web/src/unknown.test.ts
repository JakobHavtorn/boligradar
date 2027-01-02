import { expect, it } from "vitest";

import type { Field, Sentence } from "./api";
import { row } from "./test/fakeApi";
import { missingFields, whyNoAmount, whyUnknown } from "./unknown";

const field = (key: string, label: string) =>
  ({ key, label: { key: "raw", values: [label] } }) as unknown as Field;
const fields = new Map([field("rooms", "Rooms"), field("heating", "Heating")].map((one) => [one.key, one]));
const say = (key: Sentence["key"], ...values: string[]): Sentence => ({ key, values });
const reasons = {
  price: say("reason.not_found"),
  rooms: say("reason.not_found"),
  heating: say("reason.not_checked_yet"),
};

it("gives the reason that comes with the home", () => {
  expect(whyUnknown(field("heating", "Heating"), row(1, { reasons }))).toBe("not checked yet");
});

it("puts fields with the same reason together", () => {
  expect(missingFields(["price", "heating", "rooms"], row(1, { reasons }), fields)).toBe(
    "price and rooms, not found; heating, not checked yet",
  );
});

const part = (needs: string | null, why_unknown: Sentence = { key: "empty", values: [] }) => ({
  needs,
  why_unknown,
});

it("says whether an amount without a field can still be on the page", () => {
  expect(whyNoAmount(part("heating"), row(1, { reasons }))).toBe("not checked yet");
  expect(whyNoAmount(part(null), row(1, { is_read: false }))).toBe("not read yet");
  expect(whyNoAmount(part(null), row(1, { is_read: true }))).toBe("not found");
  expect(whyNoAmount(part(null, say("reason.no_house_yet")), row(1, { is_read: true }))).toBe(
    "the plot has no house yet",
  );
});
