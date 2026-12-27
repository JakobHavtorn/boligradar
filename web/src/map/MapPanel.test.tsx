import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { fakeApi, row, search } from "../test/fakeApi";
import type { CanvasProps } from "./MapCanvas";

// jsdom cannot draw a map. This one shows what the real one gets, and the end-to-end test draws the real one.
let canDraw = true;
vi.mock("./MapCanvas", () => ({
  default: (props: CanvasProps) => {
    if (!canDraw) throw new Error("no WebGL");
    return (
      <div role="region" aria-label={props.label}>
        <output>
          {JSON.stringify({ chosen: props.chosen, pointed: props.pointed, build: props.build })}
        </output>
        {props.places.map((place) => (
          <button key={place.id} onClick={() => props.onChoose?.(place.id)}>
            pin {place.id}
          </button>
        ))}
        <button onClick={() => props.onSameSpot?.([1, 2])}>group</button>
      </div>
    );
  },
}));

function show(path = "/") {
  window.history.replaceState(null, "", path);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

const map = () => screen.findByRole("region", { name: "Map of the homes" });
const state = async () => JSON.parse((await map()).querySelector("output")?.textContent ?? "") as CanvasProps;
const card = (id: number) => screen.getByText(`Prøvevej ${id}`, { selector: "li b" }).closest("li");

beforeEach(() => {
  canDraw = true;
});

describe("the map of a search", () => {
  it("is the first view, and the choice of the table is remembered", async () => {
    fakeApi([search()]);
    const user = show();
    await map();
    await user.click(screen.getByRole("button", { name: "Table" }));
    expect(screen.getByRole("table")).toBeDefined();
    expect(localStorage.getItem("boligradar:view")).toBe("table");
    await user.keyboard("m");
    await map();
  });

  it("marks a home in the list when the user presses its pin, and opens it from there", async () => {
    fakeApi([search()]);
    const user = show();
    await user.click(await screen.findByRole("button", { name: "pin 2" }));
    expect(card(2)?.getAttribute("aria-current")).toBe("true");
    expect((await state()).chosen).toBe(2);
    await user.keyboard("g");
    expect(document.activeElement).toBe(card(2));
    await user.keyboard("{Enter}");
    expect(await screen.findByRole("heading", { level: 1, name: "Prøvevej 2" })).toBeDefined();
    await user.keyboard("{Escape}");
    expect((await state()).chosen).toBe(2);
  });

  it("marks a home on the map when the user reaches it in the list", async () => {
    fakeApi([search()]);
    const user = show();
    await map();
    await user.keyboard("gj");
    expect(await state()).toMatchObject({ chosen: 2 });
    const first = card(1);
    if (first) await user.hover(first);
    // The mouse only marks a home. The map must not move with it.
    expect(await state()).toMatchObject({ chosen: 2, pointed: 1 });
  });

  it("lists the homes and the regions that it cannot show", async () => {
    fakeApi([search({ regions: [{ name: "A", postcodes: ["9999"], municipalities: [] }] })]);
    const user = show();
    await user.click(await screen.findByText("1 home is not on the map"));
    expect(screen.queryByRole("button", { name: "pin 3" })).toBeNull();
    expect(screen.getByText("No border to show for 9999.")).toBeDefined();
    await user.click(screen.getByRole("button", { name: "Prøvevej 3, Aarhus C" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Prøvevej 3" })).toBeDefined();
  });

  it("lists homes on the same spot, because they never fall apart", async () => {
    fakeApi([search()]);
    const user = show();
    await user.click(await screen.findByRole("button", { name: "group" }));
    const list = within(screen.getByRole("group", { name: "Homes on the same spot" }));
    await user.click(list.getByRole("button", { name: "Prøvevej 2, Aarhus C" }));
    expect((await state()).chosen).toBe(2);
    // The list stays, so that the user can compare them.
    await user.click(list.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("group", { name: "Homes on the same spot" })).toBeNull();
  });

  it("still has the list when the browser cannot draw it", async () => {
    canDraw = false;
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    fakeApi([search()]);
    show();
    expect(await screen.findByText(/This browser cannot show the map/)).toBeDefined();
    expect(card(1)).not.toBeNull();
  });
});

describe("the map file", () => {
  it("is downloaded from the page, with its progress, and can be stopped", async () => {
    const api = fakeApi([search()]);
    const user = show();
    await user.click(await screen.findByRole("button", { name: "Download the map" }));
    expect(await screen.findByText("100 MB of 600 MB")).toBeDefined();
    await user.click(screen.getByRole("button", { name: "Stop" }));
    await screen.findByRole("button", { name: "Download the map" });
    api.mapFile.download = { done: 0, total: 0 };
    await user.click(screen.getByRole("button", { name: "Download the map" }));
    Object.assign(api.mapFile, {
      installed: { build: "20260102", day: "2026-01-02", size: 1 },
      download: null,
    });
    expect(await screen.findByText("Map of 2 Jan 2026", {}, { timeout: 3000 })).toBeDefined();
    expect(screen.getByRole("button", { name: "Download a newer map" })).toBeDefined();
    await waitFor(async () => {
      expect((await state()).build).toBe("20260102");
    });
  });

  it("says why a download failed", async () => {
    const api = fakeApi([search()]);
    api.mapFile.problem = "The map provider answered 500.";
    show();
    expect(await screen.findByText("The map provider answered 500.")).toBeDefined();
  });
});

describe("the map of one home", () => {
  const address = {
    state: "not_found",
    looked_up: "2026-06-02T12:00:00Z",
    municipality: null,
    register_name: "Test register",
    credit: "Test credit",
  } as const;

  it("is there only when we know where the home is", async () => {
    const position = { latitude: 56, longitude: 10, source: "danbolig" };
    fakeApi([search()], [row(1)], { address: { ...address, position } });
    show("/searches/1/homes/1");
    expect(await screen.findByRole("region", { name: "Map with Prøvevej 1" })).toBeDefined();
  });

  it("never shows a wrong place", async () => {
    fakeApi([search()], [row(1)], { address: { ...address, position: null } });
    show("/searches/1/homes/1");
    expect(await screen.findByText("We do not know where the home is on a map.")).toBeDefined();
    expect(screen.queryByRole("region", { name: /^Map/ })).toBeNull();
  });
});
