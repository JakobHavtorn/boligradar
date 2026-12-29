import { expect, it } from "vitest";

import type { Field } from "./api";
import { row } from "./test/fakeApi";
import { whyUnknown } from "./unknown";

const field = (key: string, label: string, needs: string[] = []) =>
  ({ key, label, needs }) as unknown as Field;
const plot = field("plot_size", "Plot");
const ownerCost = field("owner_cost", "Owner cost (ejerudgift)");
const monthly = field("monthly_cost", "Monthly cost", ["price", "owner_cost"]);
const rating = field("own_rating", "Our own rating");
const fields = new Map([plot, ownerCost, monthly, rating].map((one) => [one.key, one]));

it.each([
  [plot, false, "not read yet"],
  [plot, true, "not found"],
  [monthly, false, "needs owner cost (ejerudgift), not read yet"],
  [monthly, true, "needs owner cost (ejerudgift), not found"],
  [rating, false, "not rated"],
])("says why a value is unknown", (one, is_read, why) => {
  expect(whyUnknown(one, row(1, { is_read, values: { price: 3_000_000 } }), fields)).toBe(why);
});

it("tells a changed part of the page from a fact that the page does not state", () => {
  const home = row(1, { unreadable: ["owner_cost"], values: {} });
  expect(whyUnknown(ownerCost, home, fields)).toBe("could not be read");
  expect(whyUnknown(plot, home, fields)).toBe("not found");
  expect(whyUnknown(monthly, home, fields)).toBe(
    "needs price, not found; owner cost (ejerudgift), could not be read",
  );
});

it("tells a register that has not answered from one without the value", () => {
  const heating = { ...field("heating", "Heating"), register_part: "buildings" };
  expect(whyUnknown(heating, row(1, { values: {} }), fields)).toBe("not checked yet");
  expect(whyUnknown(heating, row(1, { values: {}, checked: ["buildings"] }), fields)).toBe(
    "not in the register",
  );
});

it("tells a place outside the noise map from a quiet one", () => {
  const noise = { ...field("road_noise", "Road noise"), register_part: "noise" };
  expect(whyUnknown(noise, row(1, { values: {}, checked: ["noise"] }), fields)).toBe("not mapped here");
});

it("does not blame the listing when every fact is known, but no estimate exists", () => {
  const cost = { ...field("heating_cost", "Heating cost", ["heating"]), is_estimate: true };
  expect(whyUnknown(cost, row(1, { values: { heating: "Other heating" } }), fields)).toBe(
    "we cannot estimate it",
  );
});

it("gives the reason that comes with the home", () => {
  const shop = field("shop_distance", "Distance to supermarket");
  const reasons = { shop_distance: "the road network is not on this computer" };
  expect(whyUnknown(shop, row(1, { reasons }), fields)).toBe("the road network is not on this computer");
});
