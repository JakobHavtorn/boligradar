import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { words } from "./test/fakeApi";

import type { Failure, Field } from "./api";
import { Failures } from "./Failures";

const monthly = { key: "monthly_cost", label: words("Monthly cost"), unit: "kr./month" } as unknown as Field;
const label = { key: "energy_label", label: words("Energy label"), unit: "" } as unknown as Field;
const rooms = { key: "rooms", label: words("Rooms"), unit: "" } as unknown as Field;

const cost = (value: number | null, is_least = false): Failure => ({
  field: "monthly_cost",
  op: "<=",
  limit: 20_000,
  value,
  is_least,
});

it.each<[Failure, string]>([
  [
    cost(24_999.6),
    "Monthly cost is 25.000 kr./month, which is 5.000 kr./month over your limit of 20.000 kr./month",
  ],
  [
    cost(21_000, true),
    "Monthly cost is at least 21.000 kr./month, which is 1.000 kr./month over your limit of 20.000 kr./month",
  ],
  [
    cost(20_000.4),
    "Monthly cost is 20.000,4 kr./month, which is 0,4 kr./month over your limit of 20.000 kr./month",
  ],
  [cost(null), "Monthly cost is unknown, and this search hides homes where it is unknown"],
  [
    { field: "rooms", op: ">=", limit: 5, value: 3, is_least: false },
    "Rooms is 3, which is 2 under your limit of 5",
  ],
  [
    { field: "energy_label", op: "in", limit: ["A", "B"], value: "D", is_least: false },
    "Energy label is D, not one of A, B",
  ],
])("says what the home has and what the limit is", (failure, text) => {
  render(
    <Failures failures={[failure]} fields={new Map([monthly, label, rooms].map((one) => [one.key, one]))} />,
  );
  expect(screen.getByText(text)).toBeTruthy();
});
