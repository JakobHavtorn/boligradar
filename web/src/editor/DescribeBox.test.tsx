import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import type { Field, Search, Wish } from "../api";
import { fakeApi, search } from "../test/fakeApi";
import { DescribeBox } from "./DescribeBox";

const FIELDS = new Map(
  [
    {
      key: "living_area",
      label: { key: "raw", values: ["Living area"] },
      kind: "number",
      unit: "m²",
      group: "home",
    },
    {
      key: "station_distance",
      label: { key: "raw", values: ["Distance to station"] },
      kind: "number",
      unit: "km",
      group: "location",
    },
  ].map((one) => [one.key, one as unknown as Field]),
);

const near = (changes: Partial<Wish>): Wish => ({
  field: "station_distance",
  weight: 3,
  op: "=",
  value: null,
  ideal: null,
  worst: null,
  good: null,
  zero: null,
  partly: {},
  ...changes,
});

function show(now: Search, isOn = true) {
  const { model, described, own } = fakeApi([now]);
  model.is_on = isOn;
  described.answer = {
    suggestions: [
      {
        words: "at least 120 m²",
        limit: { field: "living_area", op: ">=", value: 120, if_unknown: "flag" },
        wish: null,
        has_own_number: false,
      },
      {
        words: "close to a station",
        limit: null,
        wish: near({ ideal: 0.5, worst: 2 }),
        has_own_number: true,
      },
    ],
    not_expressible: [{ words: "charming", name: "Charming", question: "Does it have old details?" }],
    left_to_user: [{ words: "near Aarhus", about: "region" }],
    refused: 1,
  };
  const onChange = vi.fn<(search: Search) => void>();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DescribeBox search={now} fields={FIELDS} onChange={onChange} />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), onChange, described, own };
}

it("changes nothing before the user ticks and adds", async () => {
  const now = search({ wishes: [near({ ideal: 0, worst: 9 })] });
  const { user, onChange, described } = show(now);
  await user.type(await screen.findByRole("textbox"), "At least 120 m²");
  await user.click(screen.getByRole("button", { name: "Suggest limits and wishes" }));
  await user.click(await screen.findByRole("checkbox", { name: /Living area at least 120 m²/ }));
  expect(Object.keys(described.asked[0] ?? {})).toEqual(["text", "must", "wishes"]);
  expect(screen.getByText(/The model chose the number. It replaces your wish of now/)).toBeTruthy();
  expect(screen.getByText(/1 did not pass our check/)).toBeTruthy();
  expect(screen.getByText("“near Aarhus”: use Regions")).toBeTruthy();
  expect(onChange).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: "Tick all" }));
  await user.click(screen.getByRole("button", { name: "Add 2 to the search" }));
  const [changed] = onChange.mock.calls[0] ?? [];
  expect(changed?.must.map((one) => one.value)).toEqual([120]);
  expect(changed?.wishes.map((one) => one.worst)).toEqual([2]);
});

it("turns what no field says into an own question", async () => {
  const { user, own } = show(search());
  await user.type(await screen.findByRole("textbox"), "charming");
  await user.click(screen.getByRole("button", { name: "Suggest limits and wishes" }));
  await user.click(await screen.findByRole("button", { name: /Does it have old details/ }));
  expect(await screen.findByText("You ask this of every home, as Charming.")).toBeTruthy();
  expect(own.questions.map((one) => one.text)).toEqual(["Does it have old details?"]);
});

it("says that the model is off", async () => {
  show(search(), false);
  expect(await screen.findByText(/The model is off/)).toBeTruthy();
});
