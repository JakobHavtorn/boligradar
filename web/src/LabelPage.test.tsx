import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { words } from "./test/fakeApi";

import { LabelPage } from "./LabelPage";
import type { Labels } from "./labels";

const question = { ask: "What it asks.", options: [], can_be_no: true };

function show() {
  const labels: Labels = {
    home: 1,
    street: "Prøvevej 1",
    labelled: 4,
    next: 9,
    parts: [
      {
        medium: "text",
        version: "v1",
        text: "Der er tre soveværelser.",
        photos: [],
        questions: [
          { ...question, key: "bedrooms", label: words("Bedrooms"), kind: "count" },
          { ...question, key: "guest_room", label: words("Guest room"), kind: "yes_no" },
          { ...question, key: "roof_year", label: words("Roof replaced"), kind: "year" },
        ],
        label: null,
        model: null,
      },
    ],
  };
  const stored: unknown[] = [];
  vi.stubGlobal("fetch", (path: string, options: RequestInit = {}) => {
    if (options.method === "PUT") {
      const body = JSON.parse(String(options.body)) as { facts: Record<string, never> };
      stored.push([path, body]);
      const [part] = labels.parts;
      labels.parts = part ? [{ ...part, label: body.facts, model: { bedrooms: 4 } }] : [];
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    return Promise.resolve(new Response(JSON.stringify(labels)));
  });
  const onNext = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <LabelPage home={1} onBack={vi.fn()} onNext={onNext} />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), stored, onNext };
}

it("stores what the person says, and shows the model only then", async () => {
  const { user, stored } = show();
  await user.type(await screen.findByRole("spinbutton", { name: "Bedrooms" }), "3");
  await user.selectOptions(screen.getByRole("combobox", { name: "Guest room" }), "No");
  expect(screen.queryByText("You and the model")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Save this label" }));

  const table = within(await screen.findByRole("table"));
  expect(stored).toEqual([
    [
      "/api/homes/1/labels/text",
      { version: "v1", facts: { bedrooms: 3, guest_room: false, roof_year: null } },
    ],
  ]);
  expect(table.getByRole("row", { name: /Bedrooms 3 4\s*Different/ })).toBeTruthy();
  expect(table.getByRole("row", { name: /Guest room No not stated\s*Different/ })).toBeTruthy();
  screen.getByText(/roof replaced\./);
});

it("continues to the next home", async () => {
  const { user, onNext } = show();
  await user.click(await screen.findByRole("button", { name: "Next home to label" }));
  expect(onNext).toHaveBeenCalledWith(9);
});
