import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within, cleanup } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { SHAPE, fakeApi, region, row, search, words } from "../test/fakeApi";
import type { CanvasProps } from "./MapCanvas";

// jsdom cannot draw a map. This one shows what the real one gets, and the end-to-end test draws the real one.
let canDraw = true;
vi.mock("./MapCanvas", () => ({
  default: (props: CanvasProps) => {
    if (!canDraw) throw new Error("no WebGL");
    return (
      <div role="region" aria-label={props.label}>
        <output>
          {JSON.stringify({
            chosen: props.chosen,
            pointed: props.pointed,
            build: props.build,
            fits: props.fits,
            regions: props.regions.map((one) => one.name),
            overlays: props.overlays
              ? {
                  on: props.overlays.on,
                  shapes: Object.keys(props.overlays.shapes),
                }
              : undefined,
          })}
        </output>
        {props.places.map((place) => (
          <button key={place.id} onClick={() => props.onChoose?.(place.id)}>
            pin {place.id}
          </button>
        ))}
        <button onClick={() => props.onSameSpot?.([1, 2])}>group</button>
        {props.onDrawn && <button onClick={() => props.onDrawn?.(SHAPE)}>stroke</button>}
        <button
          onClick={() =>
            props.overlays?.onView?.({ zoom: 15, west: 10, south: 56, east: 10.02, north: 56.01 })
          }
        >
          view
        </button>
        <button
          onClick={() =>
            props.overlays?.onShape?.("soil", {
              status: "suspected",
              number: "101-001",
              name: "Invented garage",
              report_url: "https://jord.example/report",
            })
          }
        >
          soil case
        </button>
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
const state = async () =>
  JSON.parse((await map()).querySelector("output")?.textContent ?? "") as CanvasProps & {
    overlays?: { on: string[]; shapes: string[] };
  };
const card = (id: number) => screen.getByText(`Prøvevej ${id}`, { selector: "li b" }).closest("li");

beforeEach(() => {
  canDraw = true;
});

describe("the map of a search", () => {
  it("starts at the homes of an answer, and shows all homes again", async () => {
    localStorage.setItem("boligradar:view", "map");
    fakeApi([search()], [row(1), row(2), row(3)]);
    const user = show("/searches/1?homes=2,3,99");
    await map();
    expect(screen.queryByRole("button", { name: "pin 1" })).toBeNull();
    expect(screen.getByRole("button", { name: "pin 2" })).toBeTruthy();
    expect((await state()).fits).toBe("homes");
    expect(screen.getByText(/1 of the 3 does not match the search now/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Show all homes" }));
    expect(await screen.findByRole("button", { name: "pin 1" })).toBeTruthy();
    expect((await state()).fits).toBeUndefined();
  });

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
    fakeApi([search({ regions: [{ name: "A", postcodes: ["9999"], municipalities: [], drawing: null }] })]);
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
    expect(screen.getByRole("button", { name: "Download the newest map" })).toBeDefined();
    await waitFor(async () => {
      expect((await state()).build).toBe("20260102");
    });
  });

  it("says why a download failed", async () => {
    const api = fakeApi([search()]);
    api.mapFile.problem = words("The map provider answered 500.");
    show();
    expect(await screen.findByText("The map provider answered 500.")).toBeDefined();
  });
});

describe("the map of one home", () => {
  const address = {
    state: "not_found",
    looked_up: "2026-06-02T12:00:00Z",
    municipality: null,
    is_whole_building: false,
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

describe("drawing a region", () => {
  const panel = () => within(screen.getByRole("group", { name: "Draw a region" }));
  const draw = async (user: ReturnType<typeof show>) => {
    await user.click(await screen.findByRole("button", { name: "Draw a region" }));
    await user.click(await screen.findByRole("button", { name: "stroke" }));
    return screen.findByRole("textbox", { name: /Name of the region/ });
  };

  it("says what the drawing means before it stores anything", async () => {
    const api = fakeApi([search({ regions: [region({ postcodes: ["8700"] })] })]);
    const user = show();
    const name = await draw(user);
    expect(panel().getByText(/2 collected homes are inside.*1 more/)).toBeDefined();
    expect(
      panel().getByText(/touches 2 postcodes. More homes can come, because we have not collected 8200/),
    ).toBeDefined();
    expect(api.stored[0]?.search.regions).toHaveLength(1);
    // Nothing else may cover the map while the user draws.
    expect(screen.queryByText(/A square counts homes/)).toBeNull();
    // The map does not take a second stroke now.
    expect(screen.queryByRole("button", { name: "stroke" })).toBeNull();
    await user.clear(name);
    await user.type(name, "a");
    expect(panel().getByText("Another region has this name.")).toBeDefined();
    await user.clear(name);
    await user.type(name, "By the sea{Enter}");
    await waitFor(() => {
      expect(api.stored[0]?.search.regions).toEqual([
        region({ postcodes: ["8700"] }),
        { name: "By the sea", postcodes: ["8000", "8200"], municipalities: [], drawing: SHAPE },
      ]);
    });
    expect(screen.queryByRole("group", { name: "Draw a region" })).toBeNull();
    // The map shows it at once, although the search is stored a moment later.
    await waitFor(async () => {
      expect(await state()).toMatchObject({ regions: ["A", "By the sea"] });
    });
  });

  it("stops with Escape at each step", async () => {
    const api = fakeApi([search()]);
    const user = show();
    await map();
    await user.keyboard("d");
    await screen.findByRole("button", { name: "stroke" });
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("group", { name: "Draw a region" })).toBeNull();
    await draw(user);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("group", { name: "Draw a region" })).toBeNull();
    expect(api.stored[0]?.search.regions).toEqual([]);
  });

  it("gives the reason for a drawing that cannot be used, and a new chance", async () => {
    const api = fakeApi([search()]);
    api.drawings.refusal = "The line crosses itself.";
    const user = show();
    await user.click(await screen.findByRole("button", { name: "Draw a region" }));
    await user.click(await screen.findByRole("button", { name: "stroke" }));
    expect(await panel().findByText("The line crosses itself.")).toBeDefined();
    api.drawings.refusal = null;
    await user.click(panel().getByRole("button", { name: "Draw again" }));
    await user.click(await screen.findByRole("button", { name: "stroke" }));
    expect(await panel().findByRole("button", { name: "Save and collect" })).toBeDefined();
  });

  it("asks for a clear yes when a drawing brings many requests", async () => {
    const api = fakeApi([search()]);
    const codes = Array.from({ length: 11 }, (_, index) => String(8000 + index));
    api.drawings.answer = { ...api.drawings.answer, postcodes: codes, new_postcodes: codes };
    const user = show();
    await draw(user);
    expect(panel().getByText(/Collecting 11 postcodes takes long/)).toBeDefined();
    expect(panel().getByRole("button", { name: "Collect all 11 and save" })).toBeDefined();
  });

  it("switches each overlay on and off by keyboard, and remembers the choice", async () => {
    localStorage.setItem("boligradar:view", "map");
    fakeApi([search()]);
    const user = show();
    await map();
    await user.click(screen.getByText("Overlays"));
    const noise = screen.getByRole("checkbox", { name: "Noise" });
    noise.focus();
    await user.keyboard(" ");
    expect((await state()).overlays?.on).toEqual(["noise"]);
    expect(screen.getByText("55–60 dB")).toBeDefined(); // the legend of the source
    expect(screen.getByText(/Støjkortlægning 2022, Miljøstyrelsen/)).toBeDefined(); // the source
    expect(screen.getByText(/from 2022/)).toBeDefined(); // the date
    const soil = screen.getByRole("checkbox", { name: "Soil contamination" });
    soil.focus();
    await user.keyboard(" ");
    expect((await state()).overlays?.on).toEqual(["noise", "soil"]);
    expect(JSON.parse(window.localStorage.getItem("boligradar:overlays") ?? "")).toEqual(["noise", "soil"]);
    noise.focus();
    await user.keyboard(" ");
    expect((await state()).overlays?.on).toEqual(["soil"]);
  });

  it("remembers the choice on the next visit", async () => {
    localStorage.setItem("boligradar:view", "map");
    localStorage.setItem("boligradar:overlays", JSON.stringify(["noise"]));
    fakeApi([search()]);
    const user = show();
    await map();
    await user.click(screen.getByText("Overlays"));
    expect((screen.getByRole("checkbox", { name: "Noise" }) as HTMLInputElement).checked).toBe(true);
    expect((await state()).overlays?.on).toEqual(["noise"]);
  });

  it("shows the shapes only from a zoom where the map shows streets", async () => {
    localStorage.setItem("boligradar:view", "map");
    localStorage.setItem("boligradar:overlays", JSON.stringify(["soil"]));
    fakeApi([search()]);
    const user = show();
    await map();
    await user.click(screen.getByText("Overlays"));
    expect(await screen.findByText("Zoom in to see it")).toBeDefined();
    await user.click(screen.getByRole("button", { name: "view" }));
    expect(await screen.findByText(/suspected/)).toBeDefined(); // the legend of the soil
    expect((await state()).overlays?.shapes).toEqual(["soil"]);
  });

  it("says why an overlay cannot load, and never that there is nothing", async () => {
    localStorage.setItem("boligradar:view", "map");
    const api = fakeApi([search()]);
    api.overlays.problem = "The noise map did not answer.";
    const user = show();
    await map();
    await user.click(screen.getByRole("button", { name: "view" }));
    await user.click(screen.getByText("Overlays"));
    await user.click(screen.getByRole("checkbox", { name: "Noise" }));
    expect(await screen.findByText("cannot load: The noise map did not answer.")).toBeDefined();
  });

  it("opens the report of DKJord when the user presses a registered area", async () => {
    localStorage.setItem("boligradar:view", "map");
    fakeApi([search()]);
    const user = show();
    await map();
    await user.click(screen.getByRole("button", { name: "soil case" }));
    expect(screen.getByText("Case 101-001: Invented garage")).toBeDefined();
    expect(screen.getByRole("link", { name: "Open the report of DKJord" })).toBeDefined();
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByText("Case 101-001")).toBeNull();
  });

  it("offers the aerial photos only while their token works", async () => {
    localStorage.setItem("boligradar:view", "map");
    const api = fakeApi([search()]);
    const user = show();
    await map();
    await user.click(screen.getByText("Overlays"));
    expect(screen.getByRole("checkbox", { name: "Aerial photos" })).toBeDefined();
    cleanup();
    api.overlays.all = api.overlays.all.filter((one) => one.id !== "aerial");
    const second = show();
    await map();
    await second.click(screen.getByText("Overlays"));
    expect(screen.queryByRole("checkbox", { name: "Aerial photos" })).toBeNull();
  });

  it("explains why it needs a key", async () => {
    fakeApi([search()]).drawings.problem = "This needs a key.";
    const user = show();
    await user.click(await screen.findByRole("button", { name: "Draw a region" }));
    expect(await panel().findByText("This needs a key.")).toBeDefined();
    expect(screen.queryByRole("button", { name: "stroke" })).toBeNull();
    await user.click(panel().getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("group", { name: "Draw a region" })).toBeNull();
  });

  it("draws a region again from the editor, and comes back to it", async () => {
    const drawn = region({ name: "Old", postcodes: ["8700"], drawing: SHAPE.toReversed() });
    const api = fakeApi([search({ regions: [drawn, region({ name: "Other", postcodes: ["8700"] })] })]);
    const user = show("/searches/1/edit");
    const box = within(await screen.findByRole("group", { name: "Region Old" }));
    expect(box.queryByRole("textbox", { name: "Postcodes" })).toBeNull();
    await user.click(box.getByRole("button", { name: "Draw again" }));
    await user.click(await screen.findByRole("button", { name: "stroke" }));
    await user.click(await screen.findByRole("button", { name: "Save and collect" }));
    expect(await screen.findByRole("group", { name: "Region Old" })).toBeDefined();
    await waitFor(() => {
      const [first, second] = api.stored[0]?.search.regions ?? [];
      expect(first).toEqual({ ...drawn, postcodes: ["8000", "8200"], drawing: SHAPE });
      expect(second?.name).toBe("Other");
    });
  });
});
