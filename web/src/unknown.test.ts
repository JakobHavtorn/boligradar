import { expect, it } from "vitest";

import type { Field } from "./api";
import { row } from "./test/fakeApi";
import { missingFields, whyNoAmount, whyUnknown } from "./unknown";

const field = (key: string, label: string) => ({ key, label }) as unknown as Field;
const fields = new Map([field("rooms", "Rooms"), field("heating", "Heating")].map((one) => [one.key, one]));
const reasons = { price: "not found", rooms: "not found", heating: "not checked yet" };

it("gives the reason that comes with the home", () => {
  expect(whyUnknown(field("heating", "Heating"), row(1, { reasons }))).toBe("not checked yet");
});

it("puts fields with the same reason together", () => {
  expect(missingFields(["price", "heating", "rooms"], row(1, { reasons }), fields)).toBe(
    "price and rooms, not found; heating, not checked yet",
  );
});

const part = (needs: string | null, why_unknown = "") => ({ needs, why_unknown });

it("says whether an amount without a field can still be on the page", () => {
  expect(whyNoAmount(part("heating"), row(1, { reasons }))).toBe("not checked yet");
  expect(whyNoAmount(part(null), row(1, { is_read: false }))).toBe("not read yet");
  expect(whyNoAmount(part(null), row(1, { is_read: true }))).toBe("not found");
  expect(whyNoAmount(part(null, "no house yet"), row(1, { is_read: true }))).toBe("no house yet");
});
