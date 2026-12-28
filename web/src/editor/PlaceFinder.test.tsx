import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { PlaceFinder } from "./PlaceFinder";

vi.mock("../map/PlaceMap", () => ({ PlaceMap: () => null }));

let reply: () => Promise<void>;

/** The register answers only when the test says so. */
beforeEach(() => {
  const waiting: ((response: Response) => void)[] = [];
  vi.stubGlobal("fetch", () => new Promise((resolve) => waiting.push(resolve)));
  reply = () =>
    act(async () => {
      waiting.shift()?.(new Response(JSON.stringify({ point: [10.2, 56.15] })));
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
});
afterEach(() => {
  vi.unstubAllGlobals();
});

function show(onFind: (found: unknown) => void) {
  const client = new QueryClient();
  const finder = (receive: typeof onFind) => (
    <QueryClientProvider client={client}>
      <PlaceFinder places={[]} onFind={receive} />
    </QueryClientProvider>
  );
  const { rerender, unmount } = render(finder(onFind));
  return {
    unmount,
    receiveWith: (other: typeof onFind) => {
      rerender(finder(other));
    },
  };
}

async function ask() {
  const user = userEvent.setup();
  await user.type(screen.getByRole("textbox", { name: "Street and number" }), "Prøvegade 1");
  await user.type(screen.getByRole("textbox", { name: "Postcode" }), "8000{Enter}");
  return user;
}

it("stores the address that it asked about, and gives it to the present receiver", async () => {
  const [before, now] = [vi.fn(), vi.fn()];
  const { receiveWith } = show(before);
  const user = await ask();
  await user.type(screen.getByRole("textbox", { name: "Street and number" }), "99");
  receiveWith(now);
  await reply();
  expect(now.mock.calls).toEqual([[{ address: "Prøvegade 1, 8000", point: [10.2, 56.15] }]]);
  expect(before.mock.calls).toEqual([]);
});

it("forgets an answer that comes after the user has cancelled", async () => {
  const onFind = vi.fn();
  const { unmount } = show(onFind);
  await ask();
  unmount();
  await reply();
  expect(onFind.mock.calls).toEqual([]);
});
