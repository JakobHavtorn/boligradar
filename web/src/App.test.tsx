import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { Building, House, Sentence } from "./api";
import { App } from "./App";
import { fakeApi, group, house, region, row, search, words } from "./test/fakeApi";

function show(path = "/", view = "table") {
  localStorage.setItem("boligradar:view", view);
  window.history.replaceState(null, "", path);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}
const focusedRow = () => document.activeElement?.querySelector("b")?.textContent;
const box = (name: string) => within(screen.getByRole("group", { name }));

/** Adds a field through the picker: open it, narrow the list to one field, and take the marked one. */
async function pick(user: ReturnType<typeof userEvent.setup>, label: string, name: string) {
  await user.click(await screen.findByRole("button", { name: `${label}…` }));
  await user.type(await screen.findByRole("combobox", { name: label }), `${name}{Enter}`);
}

describe("the list of homes", () => {
  it("shows the fields in Danish number format, and says what is unknown", async () => {
    fakeApi([search()], [row(1, { unknown: [words("Rooms")] })]);
    show();
    const home = (await screen.findByText("Prøvevej 1")).closest("tr");
    expect(home?.textContent).toContain("3.250.000 kr.");
    expect(home?.textContent).toContain("1972");
    expect(screen.getByTitle("Estimate").textContent).toBe("16.450 kr./month");
    expect(home?.textContent).toContain("Not known: Rooms");
    expect(screen.getAllByText("not found").length).toBeGreaterThan(0);
  });

  it.each(["table", "map"])("marks the homes that the model has read in the %s", async (view) => {
    fakeApi([search()], [row(1, { read_by_model: true }), row(2)]);
    show("/", view);
    const [mark, ...others] = await screen.findAllByRole("img", { name: "The model has read this home" });
    expect(others).toEqual([]);
    expect(mark?.closest("tr, li")?.textContent).toContain("Prøvevej 1");
  });

  it.each(["table", "map"])("marks a warning beside the home in the %s", async (view) => {
    const flag = {
      key: "flood",
      label: words("Flood risk"),
      reason: [words("The municipality has marked it.")],
    };
    fakeApi([search()], [row(1, { red_flags: [flag] }), row(2)]);
    show("/", view);
    const marks = await screen.findAllByText("Flood risk");
    expect(marks.map((mark) => mark.title)).toEqual(["The municipality has marked it."]);
  });

  it("works by keyboard, and comes back to the same home", async () => {
    fakeApi([search()]);
    const user = show();
    await screen.findByText("3 homes");
    await user.keyboard("g");
    expect(focusedRow()).toBe("Prøvevej 1");
    await user.keyboard("{ArrowDown}j{ArrowDown}k{Enter}");
    await screen.findByRole("heading", { level: 1, name: "Prøvevej 2" });
    expect(window.location.pathname).toBe("/searches/1/homes/2");
    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(focusedRow()).toBe("Prøvevej 2");
    });
  });

  it("sorts by a heading, and turns the order on a second press", async () => {
    const { evaluated } = fakeApi([search()]);
    const user = show();
    await user.click(await screen.findByRole("button", { name: "Living area" }));
    await user.click(screen.getByRole("button", { name: /Living area/ }));
    await waitFor(() => {
      expect(evaluated.at(-1)?.sort).toEqual({ field: "living_area", descending: true });
    });
  });

  it("shows a sign for a value that does not apply, beside the ones that are unknown", async () => {
    const values = { price: 1, living_area: null };
    fakeApi([search()], [row(1, { values, not_applicable: ["build_year"] })]);
    show();
    const home = (await screen.findByText("Prøvevej 1")).closest("tr");
    expect(home && within(home).getAllByText("does not apply")).toHaveLength(1);
  });

  it("sums up the search in one line", async () => {
    const must = [{ field: "price", op: "<=", value: 5_000_000, if_unknown: "flag" } as const];
    const regions = [{ name: "East", postcodes: ["8000"], municipalities: [], drawing: null }];
    fakeApi([search({ must, regions, home_types: ["house"] })]);
    show();
    expect(await screen.findByText("House in East")).toBeTruthy();
    expect(screen.getByText("price at most 5.000.000 kr.")).toBeTruthy();
  });
});

it("shows the hidden homes with the reason", async () => {
  const failures = [
    { field: "price", op: "<=", limit: 3_000_000, value: 3_250_000, is_least: false } as const,
  ];
  const { asked } = fakeApi([search()], [row(1, { failures: [...failures] })]);
  const user = show();
  await user.click(await screen.findByRole("button", { name: "Show what the limits hide" }));
  expect(await screen.findByText("1 hidden home")).toBeTruthy();
  expect(
    screen.getByText("Price is 3.250.000 kr., which is 250.000 kr. over your limit of 3.000.000 kr."),
  ).toBeTruthy();
  expect(asked()).toBe("hidden");
});

describe("news", () => {
  it("marks what changed until the user has seen it", async () => {
    const gone = row(3, { status: "gone", news: [{ kind: "gone", amount: null }] });
    const { asked } = fakeApi(
      [search()],
      [
        row(1, { news: [{ kind: "new", amount: null }] }),
        row(2, { news: [{ kind: "price", amount: -150_000 }] }),
        gone,
      ],
    );
    const user = show();
    expect(await screen.findByText("3 homes with news since your last visit")).toBeTruthy();
    expect(screen.getByText("New")).toBeTruthy();
    expect(screen.getByText("Price down 150.000 kr.")).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Prøvevej 3, Aarhus C/ })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Show only these" }));
    expect(await screen.findByText("2 new or changed homes")).toBeTruthy();
    expect(asked()).toBe("news");
    await user.click(screen.getByRole("button", { name: "Mark as seen" }));
    await waitFor(() => {
      expect(screen.queryByText("New")).toBeNull();
    });
    expect(screen.queryByText(/since your last visit/)).toBeNull();
    expect(asked()).toBe("matches");
  });
});

describe("groups beside each other", () => {
  const regions = [region({ name: "Town" }), region({ name: "By the sea" })];
  const median = { known: 5, unknown: 0, not_applicable: 0 };
  const town = group("0", {
    value: "Town",
    considered: 42,
    count: 26,
    rows: [row(1), row(2)],
    medians: [
      { ...median, field: "price", value: 4_000_000 },
      { ...median, field: "monthly_cost", value: null, known: 2, unknown: 24 },
      { ...median, field: "garage_area", value: null, known: 0, not_applicable: 26 },
    ],
  });
  const sea = group("1", {
    value: "By the sea",
    count: 8,
    considered: 8,
    rows: [row(2)],
    medians: [{ ...median, field: "price", value: 2_000_000, known: 4, unknown: 4 }],
  });

  it("compares the regions, and says what each median is based on", async () => {
    const { grouping, grouped } = fakeApi([search({ regions })]);
    grouping.groups = [town, sea];
    const user = show("/searches/1");
    await screen.findByText("3 homes");
    await user.keyboard("s");
    expect(window.location.pathname).toBe("/searches/1/compare");
    const heading = await screen.findByRole("heading", { name: "Town" });
    expect(new URLSearchParams(grouped[0]).get("by")).toBe("region");
    const column = heading.closest("section") as HTMLElement;
    expect(column.textContent).toContain("26 of 42 homes fit");
    expect(within(column).getByText("4.000.000 kr.")).toBeTruthy();
    expect(within(column).getByText("known for 2 of 26, and a median needs 3")).toBeTruthy();
    expect(within(column).getByText("does not apply")).toBeTruthy();
    expect(within(column).getAllByText("9% below 14 similar homes nearby")).toHaveLength(2);
    const widths = [...document.querySelectorAll<HTMLElement>(".median-bar i")].map((bar) => bar.style.width);
    expect(widths).toEqual(["100%", "50%"]);
    expect(screen.getByText("known for 4 of 8")).toBeTruthy();
  });

  it("moves by keyboard through a home that is in two groups, and comes back from it", async () => {
    const { grouping } = fakeApi([search({ regions })]);
    grouping.groups = [town, sea];
    const user = show("/searches/1/compare");
    await screen.findByRole("heading", { name: "Town" });
    await user.keyboard("gjj");
    expect(document.activeElement?.closest("section")?.textContent).toContain("By the sea");
    await user.keyboard("k{Enter}");
    await screen.findByRole("heading", { level: 1, name: "Prøvevej 2" });
    await user.keyboard("{Escape}");
    expect(await screen.findByRole("heading", { name: "Town" })).toBeTruthy();
  });

  it("changes the borders of a number, and goes back to round ones", async () => {
    const { grouping, grouped } = fakeApi([search()]);
    grouping.borders = [100, 150];
    grouping.groups = [
      group("0", { high: 100 }),
      group("1", { low: 100, high: 150 }),
      group("2", { low: 150 }),
    ];
    const user = show("/searches/1/compare");
    expect(await screen.findByRole("heading", { name: "100 m² to under 150 m²" })).toBeTruthy();
    await user.type(screen.getByRole("textbox", { name: "Border 3" }), "120{Enter}");
    expect(window.location.search).toBe("?by=living_area&borders=100,120,150");
    await waitFor(() => {
      expect(new URLSearchParams(grouped.at(-1)).getAll("borders")).toEqual(["100", "120", "150"]);
    });
    await user.click(screen.getByRole("button", { name: "Use round borders" }));
    expect(window.location.search).toBe("?by=living_area");
  });

  it("groups the table, and shows one group in full", async () => {
    const { grouping, grouped } = fakeApi([search({ regions })]);
    grouping.groups = [town, sea];
    const user = show("/searches/1");
    await user.selectOptions(await screen.findByRole("combobox", { name: "Group by" }), "Region");
    expect(await screen.findByRole("heading", { name: "Town" })).toBeTruthy();
    expect(screen.getAllByText("Prøvevej 2")).toHaveLength(2);
    await user.click(screen.getByRole("button", { name: "Show all 26" }));
    expect(window.location.search).toBe("?by=region&only=0");
    expect(screen.queryByRole("heading", { name: "By the sea" })).toBeNull();
    await waitFor(() => {
      expect(new URLSearchParams(grouped.at(-1)).get("only")).toBe("0");
    });
    await user.selectOptions(screen.getByRole("combobox", { name: "Group by" }), "Nothing");
    expect(await screen.findByText("Prøvevej 3")).toBeTruthy();
  });
});

describe("picked homes", () => {
  it("are picked by keyboard, stay while the user looks around, and stand side by side", async () => {
    fakeApi([search()], [row(1), row(2, { values: { ...row(2).values, living_area: 90 } }), row(3)]);
    const user = show("/searches/1");
    await screen.findByText("3 homes");
    await user.keyboard("gx");
    expect(screen.getByRole("status").textContent).toBe("1 home picked. Pick another one to compare");
    await user.keyboard("j{Enter}");
    await screen.findByRole("heading", { level: 1, name: "Prøvevej 2" });
    await user.keyboard("x");
    expect(screen.getByRole("button", { name: "Picked" })).toBeTruthy();
    await user.keyboard("v");
    expect(window.location.search).toBe("?homes=1,2");
    const area = await screen.findByRole("row", { name: /^Living area, the homes differ/ });
    expect(area.textContent).toContain("142 m²90 m²");
    // No home has an energy label that we know. So the homes are not equal there.
    await user.click(screen.getByRole("button", { name: /^Hide the \d+ rows that are equal$/ }));
    expect(screen.queryByRole("row", { name: /^Build year/ })).toBeNull();
    expect(screen.getByRole("row", { name: /^Energy label/ })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Take away Prøvevej 1" }));
    expect(window.location.search).toBe("?homes=2");
    expect(await screen.findByText(/^Pick 2 to 4 homes/)).toBeTruthy();
    await user.keyboard("{Escape}");
    expect(await screen.findByText("1 home picked")).toBeTruthy();
  });

  it("are at most four, and can be cleared", async () => {
    fakeApi(
      [search()],
      [1, 2, 3, 4, 5].map((id) => row(id)),
    );
    const user = show("/searches/1");
    for (const id of [1, 2, 3, 4]) {
      await user.click(await screen.findByRole("checkbox", { name: `Pick Prøvevej ${id} to compare` }));
    }
    const fifth = screen.getByRole("checkbox", { name: "Pick Prøvevej 5 to compare" });
    expect(fifth.hasAttribute("disabled")).toBe(true);
    expect(window.location.pathname).toBe("/searches/1");
    await user.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.queryByText(/picked/)).toBeNull();
    expect(fifth.hasAttribute("disabled")).toBe(false);
  });

  it("come from a bookmark, also when one is sold, hidden, or the same home as another", async () => {
    const over = { field: "price", op: "<=", limit: 3_000_000, value: 3_250_000, is_least: false } as const;
    fakeApi([search()], [row(1, { status: "sold" }), row(2, { failures: [over] })], {}, { 7: 2 });
    show("/searches/1/compare?homes=1,2,7,99");
    const [sold, hidden, ...others] = await screen.findAllByRole("columnheader");
    expect(sold?.textContent).toContain("Sold");
    expect(hidden?.textContent).toContain("over your limit");
    expect(others).toHaveLength(0);
    expect(screen.getByText(/turned out to be the same home/)).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toContain("Cannot open one of the homes");
    expect(localStorage.getItem("boligradar:picks:1")).toBe("1,2,7,99");
  });
});

describe("collecting", () => {
  const region = { name: "North", postcodes: ["8000"], municipalities: ["615"], drawing: null };
  const area = { kind: "postcode", code: "8000" } as const;
  const other = { kind: "municipality", code: "615" } as const;
  const state = {
    source: "danbolig",
    last_complete: "2026-06-01T12:00:00Z",
    failed: false,
    warnings: [],
    message: [],
  };
  const raw = (text: string): { key: "raw"; values: string[] }[] => [{ key: "raw", values: [text] }];

  it("names the source and the age, and shows the errors of this search only", async () => {
    const { collection } = fakeApi([search({ regions: [region] })]);
    collection.areas = [
      { ...state, area },
      { ...state, area: other, last_complete: null, failed: true, message: raw("answered 403") },
      { ...state, area: { ...area, code: "9999" }, failed: true, message: raw("not mine") },
    ];
    const user = show();
    expect(
      await screen.findByText(/^Homes from danbolig, collected 1 Jun.*, 1 not collected yet$/),
    ).toBeTruthy();
    const line = (await screen.findByRole("alert")).querySelector("summary");
    expect(line?.textContent).toBe("Collecting did not finish for 1 area");
    line?.focus();
    await user.keyboard("{Enter}");
    // The Said component marks the error as English, so the text spans several elements.
    expect((await screen.findByRole("alert")).textContent).toContain("danbolig, Horsens: answered 403");
  });

  it("shows the sentences of a run from before the kinds as their own quiet lines", async () => {
    const { collection } = fakeApi([search({ regions: [region] })]);
    collection.areas = [
      {
        ...state,
        area,
        message: [{ key: "run.no_page", values: ["Nybolig", "2"] }],
      },
      {
        ...state,
        area: other,
        message: [{ key: "run.no_page", values: ["Nybolig", "2"] }],
      },
    ];
    const user = show();
    // Both areas share the stored sentences, so they hold for both.
    const line = (await screen.findByText("The site of Nybolig has no page for 2 of the homes.")).closest(
      "summary",
    );
    expect(line).toBeTruthy();
    line?.focus();
    await user.keyboard("{Enter}");
    expect(screen.getByText(/8000, Horsens/)).toBeTruthy();
  });

  it("starts by keyboard and shows the progress", async () => {
    const { collection } = fakeApi([search({ regions: [region] })]);
    collection.areas = [{ ...state, area }];
    const user = show();
    await screen.findByRole("button", { name: "Collect now" });
    collection.activity = { source: "danbolig", area, found: 12, pages_read: 3, pages: 10 };
    collection.waiting = 1;
    await user.keyboard("c");
    expect(
      await screen.findByText("danbolig, 8000: 12 homes, 3 of 10 pages. Then 1 more region"),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Collect now" })).toBeNull();
  });

  it("counts the homes as collected while their places are checked", async () => {
    const { collection } = fakeApi([search({ regions: [region] })]);
    collection.areas = [{ ...state, area }];
    collection.is_running = true;
    collection.checking = { done: 12, all: 318 };
    show();
    expect(await screen.findByText("Checks plans and risks around the homes: 12 of 318")).toBeTruthy();
    expect(screen.getByText(/, collected /)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Collect now" })).toBeTruthy();
  });

  it("shows one line of warning for all the postcodes, and counts each home once", async () => {
    const codes = Array.from({ length: 9 }, (_, at) => String(1050 + at));
    const inner = { ...region, postcodes: codes };
    const { collection } = fakeApi([search({ regions: [inner] })]);
    // Both indexes miss the same home, so it counts once.
    collection.areas = codes.flatMap((code) =>
      ["danbolig", "home"].map((source) => ({
        ...state,
        source,
        area: { ...area, code },
        warnings: [
          {
            kind: "no_page" as const,
            site: "Nybolig",
            homes: [`Skovvej 1, ${code}`],
            note: { key: "warn.no_page" as const, values: ["Nybolig", "1"] },
          },
        ],
      })),
    );
    const user = show();
    const line = (await screen.findByText("9 homes have no page at their estate agent")).closest("summary");
    line?.focus();
    await user.keyboard("{Enter}");
    for (const code of codes) expect(screen.getByText(`Skovvej 1, ${code}`)).toBeTruthy();
  });

  it("says what each index has, and what only one of them has", async () => {
    const { coverage } = fakeApi([search({ regions: [region] })]);
    const danbolig = { source: "danbolig", homes: 41, only_here: 2, is_complete: true };
    coverage.push(
      {
        region: "Town",
        homes: 42,
        indexes: [danbolig, { source: "home", homes: 40, only_here: 1, is_complete: true }],
      },
      {
        region: "Coast",
        homes: 41,
        indexes: [danbolig, { source: "home", homes: 3, only_here: 0, is_complete: false }],
      },
    );
    const user = show();
    const line = await screen.findByText("What each index shows in 2 regions");
    line.focus();
    await user.keyboard("{Enter}");
    const town = await screen.findByText("Town");
    expect(town.parentElement?.textContent).toBe(
      "Town 42 for sale: danbolig 41 (2 only there), home 40 (1 only there)",
    );
    // A home is not missing from an index that we have not read.
    expect(screen.getByText("Coast").parentElement?.textContent).toBe(
      "Coast 41 for sale: danbolig 41, home 3 so far, not complete",
    );
  });

  it("keeps the status to three lines, with the notes that need action first", async () => {
    const { collection, coverage } = fakeApi([search({ regions: [region] })]);
    collection.areas = [
      {
        ...state,
        area,
        warnings: [
          {
            kind: "changed_page" as const,
            site: "Nybolig",
            homes: ["Skovvej 1, 8000"],
            note: { key: "warn.may_lack" as const, values: ["1", "2", "Nybolig", "no such part"] },
          },
          {
            kind: "no_page" as const,
            site: "Nybolig",
            homes: ["Skovvej 1, 8000"],
            note: { key: "warn.no_page" as const, values: ["Nybolig", "1"] },
          },
        ],
      },
    ];
    coverage.push({
      region: "North",
      homes: 42,
      indexes: [
        { source: "danbolig", homes: 41, only_here: 2, is_complete: true },
        { source: "home", homes: 40, only_here: 1, is_complete: true },
      ],
    });
    const user = show();
    // The note that needs action stands out; the rest follows in one line.
    const act = (await screen.findByRole("alert")).querySelector("summary");
    expect(act?.textContent).toContain("The page of 1 home looks changed, so some facts can be missing");
    expect((await screen.findByText("2 more notes")).closest("details")?.open).toBe(false);
    screen.getByText("2 more notes").focus();
    await user.keyboard("{Enter}");
    expect(screen.getByText("1 home has no page at their estate agent")).toBeTruthy();
    expect(screen.getByText("What each index shows in 1 region")).toBeTruthy();
  });

  it("shows the homes of a run that ended before the page saw it", async () => {
    const { collection, evaluated } = fakeApi([search({ regions: [region] })]);
    const user = show();
    await screen.findByRole("button", { name: "Collect now" });
    const before = evaluated.length;
    collection.areas = [{ ...state, area }];
    await user.keyboard("c");
    await waitFor(() => {
      expect(evaluated.length).toBeGreaterThan(before);
    });
  });
});

describe("a home", () => {
  it("leads to the next and the previous home by keyboard, and back to the same place", async () => {
    fakeApi([search()]);
    const user = show("/searches/1");
    await user.click(await screen.findByText("Prøvevej 1"));
    expect(await screen.findByText("Number 1 of 3")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Previous" }).hasAttribute("disabled")).toBe(true);
    await user.keyboard("{ArrowRight}{ArrowRight}{ArrowRight}");
    expect(await screen.findByRole("heading", { name: "Prøvevej 3" })).toBeTruthy();
    await user.keyboard("k");
    expect(await screen.findByRole("heading", { name: "Prøvevej 2" })).toBeTruthy();
    await user.keyboard("{Escape}");
    await screen.findByRole("heading", { name: "3 homes" });
    expect(document.activeElement?.textContent).toContain("Prøvevej 2");
  });

  it("reads the sales that the user copied from OIS, and adds them after a check", async () => {
    const details: Partial<House> = {};
    fakeApi([search()], undefined, details);
    show("/searches/1/homes/1");
    const user = userEvent.setup();
    await user.click(await screen.findByText("Copy the sales from OIS"));
    await user.click(screen.getByLabelText("The page of OIS"));
    await user.paste("Salg 02-03-2015 2.000.000 kr.");
    const sales = screen.getByRole("region", { name: "Earlier sales" });
    expect(await within(sales).findByText("2 Mar 2015: 2.000.000 kr.")).toBeTruthy();
    expect(details.sales).toBeUndefined();
    await user.click(within(sales).getByRole("button", { name: "Add this sale" }));
    expect(await within(sales).findByLabelText("Not a normal sale")).toBeTruthy();
    await user.click(within(sales).getByText("Type a sale"));
    await user.type(within(sales).getByLabelText("Date of the sale"), "1998-11-30");
    await user.type(within(sales).getByLabelText("Price of the sale"), "900.000");
    await user.click(within(sales).getByRole("button", { name: "Add" }));
    await waitFor(() => {
      expect(details.sales?.map(({ price }) => price)).toEqual([2_000_000, 900_000]);
    });
    await user.click(await within(sales).findByRole("button", { name: "Remove the sale of 30 Nov 1998" }));
    await waitFor(() => {
      expect(details.sales).toHaveLength(1);
    });
  });

  it("stores notes and questions, also when the user leaves at once", async () => {
    const details: Partial<House> = {};
    fakeApi([search()], undefined, details);
    const user = show("/searches/1/homes/1");
    await user.type(await screen.findByRole("textbox", { name: "Notes" }), "Nice garden");
    await user.type(screen.getByRole("textbox", { name: "New question" }), "How old is the roof?{Enter}");
    await user.click(screen.getByRole("checkbox", { name: "How old is the roof?" }));
    await user.click(screen.getByRole("button", { name: "Next" }));
    await user.click(await screen.findByRole("button", { name: "Previous" }));
    const questions = [{ text: "How old is the roof?", is_answered: true }];
    await waitFor(() => {
      expect(details.notes).toEqual({ text: "Nice garden", questions });
    });
    expect(await screen.findByDisplayValue("Nice garden")).toBeTruthy();
  });

  const point = { status: "for_sale", source: "danbolig", change: null } as const;

  it("shows where each value comes from, what is unknown, and what the price did", async () => {
    fakeApi([search()], undefined, {
      stated: {
        price: [
          { source: "danbolig", value: 3_250_000, since: "2026-06-02T12:00:00Z", model_found_it_in: null },
        ],
      },
      prices: [
        { ...point, since: "2026-05-01T12:00:00Z", price: 3_400_000 },
        { ...point, since: "2026-06-02T12:00:00Z", price: 3_250_000, change: -150_000 },
      ],
    });
    show("/searches/1/homes/1");
    const line = async (name: RegExp) => within(await screen.findByRole("row", { name }));
    const price = await screen.findByRole("button", { name: "About Price" });
    expect(price.nextElementSibling?.textContent).toBe("danbolig, read 2 Jun 2026");
    expect(screen.getByText("Energy label").nextElementSibling?.textContent).toBe("not found");
    expect((await line(/^2 Jun 2026/)).getByText("Down 150.000 kr.")).toBeTruthy();
    expect((await line(/^1 May 2026/)).getByText("First seen")).toBeTruthy();
  });

  it("links to the seller's own page, and shows both prices when the sources differ", async () => {
    const since = "2026-06-02T12:00:00Z";
    const listing = {
      ...{ source: "home", url: "https://home.example/1", own: true, agent: "home", posted: null },
      ...{ email: null, shop: null, case_number: null },
    };
    fakeApi([search()], undefined, {
      listing,
      stated: {
        price: [
          { source: "home", value: 3_250_000, since, model_found_it_in: null },
          { source: "danbolig", value: 3_400_000, since: "2026-05-01T12:00:00Z", model_found_it_in: null },
        ],
      },
      prices: [
        { ...point, since: "2026-05-01T12:00:00Z", price: 3_400_000 },
        { ...point, since, price: 3_250_000, source: "home" },
      ],
    });
    show("/searches/1/homes/1");
    expect(await screen.findByText(/^home sells this home/)).toBeTruthy();
    const links = screen
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"))
      .filter((href) => href && !href.startsWith("#") && !href.startsWith("mailto:"));
    // "Get the reports" leads to the same page of the agent.
    expect(new Set(links)).toEqual(new Set([listing.url, "https://www.ois.dk"]));
    expect(screen.getByRole("link", { name: "Get the reports" }).getAttribute("href")).toBe(listing.url);
    // The email to the agent opens with no recipient, because we know no address of it.
    expect(screen.getByRole("link", { name: "Write to the agent" }).getAttribute("href")).toMatch(
      /^mailto:\?subject=/,
    );
    expect(screen.getByText("danbolig says 3.400.000 kr., read 1 May 2026")).toBeTruthy(); // in one place
    expect(screen.getByRole("row", { name: /^2 Jun 2026/ }).textContent).toContain("According to home");
  });

  it("lists the other listings, and takes a wrong match apart by keyboard", async () => {
    const other = { source: "danbolig", url: "https://other.example/1", is_shown: true, combined_from: 7 };
    const { apart } = fakeApi([search()], undefined, {
      other_listings: [
        other,
        { ...other, source: "EDC", is_shown: false, combined_from: null },
        { ...other, source: "home", url: null, combined_from: null },
      ],
    });
    const user = show("/searches/1/homes/1");
    const button = await screen.findByRole("button", { name: "Not the same home" });
    expect(screen.getByText(/which no longer shows it/)).toBeTruthy();
    // Only a seller has a page of its own. An index would lead to the seller's page again.
    expect(screen.getByText("home shows it too")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "home" })).toBeNull();
    button.focus();
    await user.keyboard("{Enter}");
    await waitFor(() => {
      expect(apart).toEqual(["PUT /api/homes/7/apart"]);
    });
    await waitFor(() => {
      expect(document.activeElement?.textContent).toBe("Listings of this home");
    });
  });

  it("names a possible duplicate, and lets the user undo a separation", async () => {
    const related = {
      id: 2,
      street: "Prøvevej 2, st.",
      postcode: "8000",
      price: 3_100_000,
      sources: ["home"],
    };
    const { apart } = fakeApi([search()], [row(1, { may_be_twice: true }), row(2)], {
      related: [
        { ...related, is_kept_apart: false },
        { ...related, id: 3, street: "Prøvevej 3", is_kept_apart: true },
      ],
    });
    const user = show();
    await user.click(await screen.findByText("May be in the list twice"));
    await screen.findByText(/^This may be the same home as/);
    await user.click(screen.getByRole("button", { name: "Compare the addresses again" }));
    await waitFor(() => {
      expect(apart).toEqual(["DELETE /api/homes/1/apart"]);
    });
    await user.click(screen.getByRole("button", { name: "Prøvevej 2, st." }));
    expect(window.location.pathname).toBe("/searches/1/homes/2");
  });

  it("joins what the listing and the reading say about a garage", async () => {
    const fact = {
      label: words(""),
      confidence: "high" as const,
      evidence: [
        {
          source: "danbolig",
          quote: "integreret garage til 2 biler",
          photo: null,
          caption: null,
          finding: null,
        },
      ],
    };
    const facts = [
      { ...fact, key: "kind", value: "closed" },
      { ...fact, key: "placement", value: "integrated" },
      { ...fact, key: "cars", value: 2 },
    ];
    fakeApi([search()], [row(1)], {
      covered_parking: [
        { kind: "garage", area: 20, is_stated: true, facts },
        { kind: "carport", area: null, is_stated: false, facts: [] },
      ],
    });
    show("/searches/1/homes/1");
    const section = within(await screen.findByRole("region", { name: "Garages and carports" }));
    expect(section.getByRole("row", { name: /^Garage/ }).textContent).toBe(
      "Garageintegreret garage til 2 biler20 m²inside the houseroom for 2 cars",
    );
    expect(section.getByRole("row", { name: /^Carport/ }).textContent).toContain("Only the text names it");
    expect(section.getByText(/one can be here twice/)).toBeTruthy();
  });

  it("says what does not apply to an apartment, and never as something unknown", async () => {
    const apartment = row(1, {
      home_type: "apartment",
      values: { price: 2_000_000 },
      not_applicable: ["living_area", "garage_area"],
      score: { points: 100, best: 100 },
    });
    const wish = { op: "=", weight: 3, value: null, partly: {}, good: null, zero: null } as const;
    const wishes = [
      { ...wish, field: "garage_area", ideal: 40, worst: 0 },
      { ...wish, field: "price", ideal: 0, worst: 1 },
    ];
    fakeApi([search({ home_types: ["apartment"], wishes })], [apartment]);
    show("/searches/1/homes/1");
    expect(
      await screen.findByText(/^Does not apply to this home: (Living area; Garage|Garage; Living area)\.$/),
    ).toBeTruthy();
    expect(screen.queryByRole("row", { name: /^Garage/ })).toBeNull();
    expect(
      screen.getByText("Does not apply to this home: Garage. The other wishes share those points."),
    ).toBeTruthy();
  });

  it("says what the costs of an apartment leave open, in the words of the listing", async () => {
    const remarks = [
      {
        label: words("Loan"),
        text: words("Not counted here."),
        quotes: ["Der er et fælleslån."],
        is_known: false,
      },
    ];
    fakeApi([search()], undefined, { costs: { ...house(row(1)).costs, remarks } });
    show("/searches/1/homes/1");
    expect((await screen.findByText("Der er et fælleslån.")).tagName).toBe("Q");
    expect(screen.getByText(/^Not counted here\./)).toBeTruthy();
  });

  it("shows a plot without anything of a house, and says why its total is unknown", async () => {
    const plot = row(1, {
      home_type: "plot",
      values: { price: 500_000, plot_size: 800 },
      not_applicable: ["living_area", "maintenance", "heating_cost"],
    });
    const part = {
      needs: null,
      why_unknown: { key: "empty", values: [] } as Sentence,
      is_estimate: false,
    };
    const house_to_build = {
      ...part,
      label: words("The house to build"),
      amount: null,
      why_unknown: { key: "reason.no_house_yet", values: [] } as Sentence,
    };
    const costs = {
      ...house(plot).costs,
      monthly: [{ ...part, needs: "price", label: words("Loan after tax"), amount: 2_000 }, house_to_build],
      monthly_known: 2_000,
      monthly_missing: [words("The house to build")],
      loan: 400_000,
      mortgage: 200_000,
      mortgage_share: 0.4,
    };
    const surroundings = { ...house(plot).surroundings, can_check: true, has_building: false };
    fakeApi([search({ home_types: ["plot"] })], [plot], { costs, surroundings });
    show("/searches/1/homes/1");
    expect(await screen.findByRole("heading", { name: "At least 2.000 kr. a month" })).toBeTruthy();
    expect(screen.getByText("The house to build").nextElementSibling?.textContent).toBe(
      "the plot has no house yet",
    );
    expect(screen.queryByText(/estimate per year/)).toBeNull();
    expect(
      screen.getByRole("row", { name: /^Mortgage, at most 40% of the price/, hidden: true }),
    ).toBeTruthy();
    expect(screen.queryByText(/The building register/)).toBeNull();
    expect(screen.getByRole("heading", { name: "Property and land" })).toBeTruthy();
  });

  it("shows the payment during and after the interest-only years, and where the rate comes from", async () => {
    const part = {
      needs: "price",
      why_unknown: { key: "empty", values: [] } as Sentence,
      is_estimate: false,
      label: words("Loan after tax"),
      amount: 9_000,
    };
    const plain = house(row(1)).costs;
    const costs = {
      ...plain,
      monthly: [part],
      monthly_known: 9_000,
      loan: 2_400_000,
      mortgage: 2_400_000,
      mortgage_share: 0.8,
      bank_loan: 0,
      terms: {
        ...plain.terms,
        type: "f5" as const,
        interest_only_years: 10,
        rates: { ...plain.terms.rates, interest_rate: 3, source: "search", entered: "2026-12-01" },
      },
      payment: 9_000,
      payment_after: 12_500,
      payment_changes_in: 2036,
    };
    fakeApi([search()], [row(1)], { costs });
    show("/searches/1/homes/1");
    expect(
      await screen.findByRole("row", { name: /^Payment per month, the first 10 years/, hidden: true }),
    ).toBeTruthy();
    expect(
      screen.getByRole("row", { name: /^Payment per month, from 2036 12\.500 kr\./, hidden: true }),
    ).toBeTruthy();
    expect(
      screen.getByText(/^F5, 3%, 30 years\. Entered in the search, 1 Dec 2026\. The payment of the/),
    ).toBeTruthy();
  });

  it("shows no land and no valuation for a cooperative home, because the association has them", async () => {
    const surroundings = { ...house(row(1)).surroundings, can_check: true, has_own_property: false };
    fakeApi([search()], [row(1, { home_type: "cooperative_home" })], { surroundings });
    show("/searches/1/homes/1");
    expect(await screen.findByText("The building register is not checked yet.")).toBeTruthy();
    expect(screen.getByText(/^The association owns the land/)).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Property and land" })).toBeNull();
  });

  it("has the same names beside the page as over its parts", async () => {
    fakeApi([search()]);
    show("/searches/1/homes/1");
    const contents = within(await screen.findByRole("navigation", { name: "Parts of the page" }));
    const links = contents.getAllByRole("link");
    const names = links.map((link) => link.querySelector("b")?.textContent);
    const own = (one: HTMLElement) => one.closest(".page-part") !== null;
    const parts = screen.getAllByRole("heading", { level: 2 }).filter(own);
    expect(names).toEqual(parts.map((part) => part.textContent));
    expect(links.map((link) => link.getAttribute("href"))).toEqual(parts.map(({ id }) => `#${id}`));
  });

  it("explains a value by keyboard, and Escape closes the help and not the page", async () => {
    fakeApi([search()], undefined, {
      stated: {
        price: [
          { source: "danbolig", value: 3_250_000, since: "2026-06-02T12:00:00Z", model_found_it_in: null },
        ],
      },
    });
    const user = show("/searches/1/homes/1");
    const sign = await screen.findByRole("button", { name: "About Price" });
    expect(screen.queryByRole("tooltip")).toBeNull();
    act(() => {
      sign.focus();
    });
    expect(screen.getByRole("tooltip").textContent).toBe("danbolig, read 2 Jun 2026");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("tooltip")).toBeNull();
    expect(window.location.pathname).toBe("/searches/1/homes/1");
    await user.keyboard("{Escape}");
    expect(window.location.pathname).toBe("/searches/1");
  });

  it("draws the prices of similar homes, with this home and the median", async () => {
    const neighbour = { postcode: "8000", city: "Aarhus C", home_type: "house", area: 120 } as const;
    const prices = [21_000, 25_000, 26_000, 40_000];
    const near = prices.map((price, id) => ({ ...neighbour, id, street: "Prøvevej", price_per_m2: price }));
    fakeApi([search()], [row(1, { values: { price_per_m2: 30_000, price_vs_similar: 18 } })], {
      neighbours: { price_vs_similar: near },
    });
    show("/searches/1/homes/1");
    const plot = await screen.findByRole("img", { name: /^4 homes, from 21\.000/ });
    expect(plot.getAttribute("aria-label")).toMatch(/The median is 25\.500.*This home is at 30\.000/);
    expect(plot.textContent).toBe("This homeMedian");
  });

  it("shows the homes that its price is compared with, and opens one of them", async () => {
    const neighbour = { id: 2, street: "Prøvevej 2", postcode: "8000", city: "Aarhus C", home_type: "house" };
    const neighbours = {
      price_vs_similar: [{ ...neighbour, area: 120, price_per_m2: 25_000 } as const],
    };
    fakeApi([search()], undefined, { neighbours: neighbours as unknown as House["neighbours"] });
    const user = show("/searches/1/homes/1");
    expect(await screen.findByText("9% below 14 similar homes nearby")).toBeTruthy();
    expect(screen.queryByText(/homes in 8000/)).toBeNull(); // The postcode is for the comparison of homes.
    expect(screen.getByText(/not what homes were sold for/)).toBeTruthy();
    await user.click(screen.getByText("Show the home"));
    await user.click(screen.getByRole("button", { name: "Prøvevej 2" }));
    expect(window.location.pathname).toBe("/searches/1/homes/2");
  });

  it("shows a pond that a text names and the map lacks, with its source", async () => {
    const since = "2026-12-28T12:00:00Z";
    const text = { source: "danbolig", value: true, since, model_found_it_in: "text" } as const;
    const map = { source: "GeoDanmark", value: false, since, model_found_it_in: null };
    const section = async (first: object) => {
      fakeApi([search()], undefined, {
        values: { lake_on_plot: true },
        stated: { lake_on_plot: [first, map] },
      } as Partial<House>);
      show("/searches/1/homes/1");
      const heading = await screen.findByRole("heading", { name: "Risks and rules" });
      const shown = heading.parentElement?.textContent;
      cleanup();
      return shown;
    };
    const read = await section(text);
    expect(read).toContain("Lake or pond (sø) on the plot, not on the map");
    expect(read).toContain("Source: the text of danbolig. A model read this, so it can be wrong.");
    const said = await section({ ...text, source: null });
    expect(said).toContain("Source: you.");
    expect(said).not.toContain("A model read this");
  });

  it("tells an address that was not found from one that was not looked up", async () => {
    const address = {
      state: "found",
      looked_up: "2026-06-02T12:00:00Z",
      municipality: "Aarhus",
      is_whole_building: false,
      register_name: "Test register",
      credit: "Test credit",
      position: { latitude: 56.1, longitude: 10.2, source: null },
    } as const;
    const section = async (changes: object) => {
      fakeApi([search()], undefined, { address: { ...address, ...changes } });
      show("/searches/1/homes/1");
      const text = (await screen.findByRole("heading", { name: "Address" })).parentElement?.textContent;
      cleanup();
      return text;
    };
    expect(await section({})).toContain(
      "in Aarhus municipality. Test register, read 2 Jun 2026. Test credit",
    );
    const listed = { latitude: 56.1, longitude: 10.2, source: "home" };
    expect(await section({ state: "not_found", position: listed })).toMatch(
      /^AddressNot found in the address register.*the position that home states/,
    );
    expect(await section({ is_whole_building: true })).toContain(
      "We know the building, but not which home in it",
    );
    const unknown = { state: "not_looked_up", looked_up: null, position: null };
    expect(await section(unknown)).toMatch(/Not looked up.*yet/);
  });

  it("never shows a place that was not checked as one without risk", async () => {
    const checked = { looked_up: "2026-12-28T12:00:00Z", credit: "Test credit" };
    const water = { hollow: null, threats: [], municipality_has_marks: true };
    const section = async (surroundings: object) => {
      fakeApi([search()], undefined, {
        surroundings: {
          can_check: true,
          has_building: true,
          has_own_property: true,
          property: null,
          buildings: null,
          plans: null,
          open_water: null,
          nature: null,
          heritage: null,
          water: null,
          soil: null,
          noise: null,
          valuation: null,
          school_district: null,
          ...surroundings,
        },
      });
      show("/searches/1/homes/1");
      const heading = await screen.findByRole("heading", { name: "Risks and rules" });
      const text = heading.parentElement?.textContent;
      cleanup();
      return text;
    };
    expect(await section({ can_check: false })).toMatch(/Not checked, because the address register/);
    expect((await section({}))?.match(/Not checked yet/g)).toHaveLength(7);
    expect(await section({ water: { ...checked, found: water } })).toMatch(
      /^Risks and rules.*Not marked, and not in a hollow.*has not marked this place.*Read 28 Dec 2026\..*Test credit$/,
    );
    const unmarked = { ...water, municipality_has_marks: false };
    expect(await section({ water: { ...checked, found: unmarked } })).toContain(
      "has not marked any place for flooding or erosion, so this tells nothing about the home",
    );
    const waters = (...waters: object[]) => section({ open_water: { ...checked, found: { waters } } });
    expect(await waters()).toContain("None on the map within 100 m");
    const stream = { type: "stream", distance: 60, on_plot: 0, is_protected: true };
    expect(await waters(stream)).toContain("None on the plot. Within 100 m: stream (vandløb)");
    const pond = await waters({ type: "lake", distance: 0, on_plot: 120, is_protected: false }, stream);
    expect(pond).toContain("Lake or pond (sø) on the plot");
    expect(pond).toContain("Lake or pond (sø), 120 m² of it on the plot, not registered as protected");
    expect(pond).toContain("Stream (vandløb), 60 m from the plot, protected (§ 3)");
    expect(pond).toContain("Ask the municipality before you change it.");
    const nature = {
      areas: [],
      share: 0,
      has_stream: false,
      types_nearby: [],
      has_stream_nearby: false,
    };
    expect(await section({ nature: { ...checked, found: nature } })).toContain(
      "None registered, which does not mean none",
    );
    const wet = {
      areas: [{ type: "lake", on_plot: 320 }],
      share: 12,
      has_stream: true,
      types_nearby: ["lake", "bog"],
      has_stream_nearby: true,
    };
    const shown = await section({ nature: { ...checked, found: wet } });
    expect(shown).toContain("Lake or pond (sø), stream (vandløb); 12% of the plot");
    expect(shown).toContain("Lake or pond (sø), 320 m² of it on the plot");
    expect(shown).toContain("Near the plot, within 100 m: bog (mose).");
    const nearby = { ...nature, types_nearby: ["lake"], has_stream_nearby: true };
    expect(await section({ nature: { ...checked, found: nearby } })).toContain(
      "None registered on the plot. Within 100 m: lake or pond (sø), stream (vandløb)",
    );
    expect(shown).toContain("you need a permit from the municipality");
    expect(await section({ heritage: { ...checked, found: null } })).toContain(
      "The register does not have this home",
    );
    const nothing = { cases: [], near: 100, in_classified_area: false, report_url: null };
    expect(await section({ soil: { ...checked, found: nothing } })).toContain("That does not mean clean");
    const old = {
      number: "751-1",
      name: "Opdigtet renseri",
      statuses: ["documented"],
      nuance: "f2",
      distance: 12,
      on_plot: true,
    };
    const cases = [old, { ...old, number: "751-2", nuance: null, on_plot: false }];
    expect(await section({ soil: { ...checked, found: { ...nothing, cases } } })).toMatch(
      /on this land:Opdigtet renseri documented \(V2\), case 751-1, F2.*within 100 m:.*751-2, 12 m away/,
    );
    const quiet = { day: null, night: null, nearby: null };
    const noise = { road: quiet, all_roads_mapped: true, rail: quiet, airport: quiet };
    expect(await section({ noise: { ...checked, found: noise } })).toContain("Roads: below 55 dB");
    const elsewhere = { ...noise, all_roads_mapped: false, rail: { day: 75, night: 65, nearby: 75 } };
    expect(await section({ noise: { ...checked, found: elsewhere } })).toMatch(
      /Roads: not known.*Railways: 75 dB or more over a day, 65 to 70 dB at nightCopenhagen/,
    );
    const shielded = { ...noise, rail: { day: null, night: 50, nearby: 70 } };
    expect(await section({ noise: { ...checked, found: shielded } })).toContain(
      "Railways: below 55 dB over a day, 50 to 55 dB at night. The loudest spot within 50 m: 70 to 75 dB",
    );
  });

  it("names the nearest places, and says why one is unknown", async () => {
    const home = row(1, { reasons: { park_distance: { key: "reason.being_calculated", values: [] } } });
    const shop = {
      field: "shop_distance",
      name: "Prøvekøb",
      km: 0.85,
      walk: 10.2,
      bike: 3.4,
      ferry: false,
      point: null,
    };
    fakeApi([search()], [home], { near: [shop] });
    show("/searches/1/homes/1");
    const near = within(await screen.findByRole("region", { name: "Neighbourhood" }));
    expect(
      near.getByRole("row", { name: /Supermarket.*Prøvekøb.*0,85 km.*10 min on foot, 3 min by bike/ }),
    ).toBeTruthy();
    expect(near.getByRole("row", { name: /Park.*Being calculated/ })).toBeTruthy();
  });

  it("shows each trip with both modes, and lets the user choose another place", async () => {
    const bike = {
      mode: "bike" as const,
      minutes: 21.4,
      km: 6.1,
      ferry: false,
      leaves: null,
      walk_only: false,
    };
    const option = { name: "Prøvehuset", point: [10.1, 56.1] as [number, number], difference: 34.2 };
    const { chosen } = fakeApi([search()], undefined, {
      travel: {
        trips: [
          {
            name: "Out",
            people: ["Ea", "Bo"],
            stops: ["home", "Daycare", "Office"],
            times_per_week: 5,
            chosen_mode: "auto",
            arrive_by: "08:00:00",
            way: { mode: "car", minutes: 14, km: 7.25, ferry: true, leaves: null, walk_only: false },
            other: bike,
            weekly: 140,
          },
          {
            name: "Lost",
            people: ["Ea"],
            stops: ["home", "Office"],
            times_per_week: 1,
            chosen_mode: "bike",
            arrive_by: "08:00:00",
            way: null,
            other: null,
            weekly: 0,
          },
        ],
        chosen: [
          {
            place: "Daycare",
            kind: "daycare",
            name: "",
            point: [10, 56],
            reason: "by_user",
            options: [option],
          },
        ],
        spots: [],
      },
    });
    const user = show("/searches/1/homes/1");
    const near = within(await screen.findByRole("region", { name: "Neighbourhood" }));
    const row = near.getByRole("row", { name: /^Out/ }).textContent;
    expect(row).toMatch(
      /The home, Daycare, Office.*14 min by car.*7,25 km, 5 times a week, 2 people: 140 min/,
    );
    expect(row).toMatch(/With a ferry. The wait is not counted.*21 min by bike/);
    expect(near.getByRole("row", { name: /Lost.*No route/ })).toBeTruthy();
    expect(near.getByText("Times by car are without queues.")).toBeTruthy();
    const place = within(near.getByRole("group", { name: "Daycare" }));
    expect(place.getByText("A place without a name")).toBeTruthy();
    expect(place.getByText(/not guaranteed/)).toBeTruthy();
    expect(place.getByText("34 min a week more")).toBeTruthy();
    await user.click(place.getByRole("button", { name: "Use this one" }));
    await user.click(place.getByRole("button", { name: "Let Boligradar choose" }));
    await waitFor(() => {
      expect(chosen).toEqual([
        ["Daycare", { chosen: { name: option.name, point: option.point } }],
        ["Daycare", { chosen: null }],
      ]);
    });
  });

  it("shows the plans, the protection and the warnings with their reasons", async () => {
    const checked = { looked_up: "2026-12-28T12:00:00Z", credit: "Test credit" };
    const plan = {
      use: "Boligområde",
      since: "2004-11-23",
      until: null,
      url: "https://plan.example/1.pdf",
      rules: null,
    };
    const rules = {
      share: 25,
      floors: 2,
      height: null,
      zone: "Byzone",
      part: "II",
      is_part_unknown: false,
      differs_by_use: true,
    };
    fakeApi([search()], undefined, {
      red_flags: [
        { key: "hollow", label: words("Rain can collect"), reason: [words("40 mm of rain fills it.")] },
      ],
      surroundings: {
        can_check: true,
        has_building: true,
        has_own_property: true,
        property: null,
        buildings: null,
        plans: {
          ...checked,
          found: {
            adopted: [{ ...plan, number: "12", name: "Prøveplan", rules }],
            proposed: [],
            nearby: [{ ...plan, number: "13", name: "Rækkehuse", since: "2026-11-02", until: "2027-01-11" }],
            near: 500,
          },
        },
        open_water: null,
        nature: null,
        heritage: { ...checked, found: { is_listed: false, preservation_value: 3 } },
        water: null,
        soil: null,
        noise: null,
        valuation: null,
        school_district: null,
      },
    });
    show("/searches/1/homes/1");
    const section = within(await screen.findByRole("region", { name: "Risks and rules" }));
    expect(section.getByRole("link", { name: "12 Prøveplan" }).getAttribute("href")).toBe(plan.url);
    expect(section.getByText("Boligområde, from 23 Nov 2004")).toBeTruthy();
    const allowed = within(section.getByRole("table", { name: /^Part II of the plan/ }));
    expect(allowed.getByRole("row", { name: /bebyggelsesprocent.*25%/ })).toBeTruthy();
    expect(allowed.getByRole("row", { name: /^Greatest height not stated in the register/ })).toBeTruthy();
    expect(section.getByText(/other numbers for some uses/)).toBeTruthy();
    expect(section.getByText(/The municipality decides/)).toBeTruthy();
    expect(section.getByText("Boligområde, hearing until 11 Jan 2027")).toBeTruthy();
    expect(section.getByText(/not listed \(fredet\)\. Its preservation value is 3/)).toBeTruthy();
    expect(within(screen.getByRole("list", { name: "Warnings" })).getByRole("listitem").textContent).toBe(
      "Rain can collect. 40 mm of rain fills it.",
    );
  });

  it("shows the buildings and the land, and what a register says beside the listing", async () => {
    const parcels = [{ number: "12a", district: "Prøveby", area: 640 }];
    const found = { number: 7, land_number: 7, has_own_land: true, parcels };
    const property = { looked_up: "2026-12-28T12:00:00Z", credit: "Test credit", found };
    const building: Building = {
      kind: "home",
      build_year: 1972,
      rebuilt_year: null,
      area: 120,
      living_area: 120,
      footprint: 120,
      garage: null,
      carport: null,
      floors: 1,
      walls: "Brick",
      roof: "Clay tiles",
      heating: "Heat pump",
      extra_heating: null,
      can_have_asbestos_roof: false,
    };
    const buildings = {
      ...property,
      found: {
        unit: { living_area: 120, rooms: 5, bathrooms: 2, toilets: 2 },
        main: building,
        basement: 0,
        basement_to_live_in: 0,
        used_attic: 40,
        others: [{ ...building, kind: "garage" as const, footprint: 40, build_year: 1980 }],
      },
    };
    fakeApi([search()], undefined, {
      surroundings: {
        can_check: true,
        has_building: true,
        has_own_property: true,
        property,
        buildings,
        plans: null,
        open_water: null,
        nature: null,
        heritage: null,
        water: null,
        soil: null,
        noise: null,
        valuation: null,
        school_district: null,
      },
      stated: {
        living_area: [
          { source: "danbolig", value: 145, since: "2026-12-01T12:00:00Z", model_found_it_in: null },
          { source: "Matriklen", value: 140, since: "2026-12-28T12:00:00Z", model_found_it_in: null },
        ],
      },
    });
    show("/searches/1/homes/1");
    const section = within(await screen.findByRole("region", { name: "The home" }));
    expect(screen.getByText("Property number (BFE) 7.")).toBeTruthy();
    expect(section.getByText("Other buildings: Garage, 40 m², from 1980.")).toBeTruthy();
    expect(section.getByText(/^Buildings cover 160 m² of the 640 m², or 25%/)).toBeTruthy();
    expect(section.getByRole("row", { name: /^Attic in use.*40 m²$/ })).toBeTruthy();
    expect(section.queryByText("Rebuilt or extended")).toBeNull();
    expect(screen.getByText("Land (matrikel): 12a Prøveby, 640 m².")).toBeTruthy();
    expect(screen.getByText(/^Matriklen says 140 m², read 28 Dec 2026/)).toBeTruthy();
  });

  it("says that another agent has the details", async () => {
    const listing = {
      source: "danbolig",
      url: "https://listing.example/1",
      own: false,
      agent: "Opdigtet Bolig",
      email: null,
      shop: null,
      case_number: null,
    };
    fakeApi([search()], undefined, {
      listing: { ...listing, posted: null },
    });
    show("/searches/1/homes/1");
    expect(await screen.findByText(/^Opdigtet Bolig sells this home.*on that agent's site/)).toBeTruthy();
    const target = (name: string) => screen.getByRole("link", { name }).getAttribute("href") ?? "";
    expect(target("try danbolig's link")).toBe(listing.url);
    expect(new URL(target("Search for the listing")).searchParams.get("q")).toBe(
      '"Prøvevej 1" 8000 Aarhus C Opdigtet Bolig til salg',
    );
  });

  it("shows where the score comes from", async () => {
    const score = { points: 41.6, best: 74.9 };
    const parts = [
      { field: "living_area", most: 60, points: 41.6 },
      { field: "build_year", most: 33.3, points: null },
    ];
    const group = { group: "home", most: 100, points: 41.6, unknown: 33.3, parts } as const;
    fakeApi([search()], [row(1, { score })], {
      score_groups: [group as never],
    });
    show("/searches/1/homes/1");
    expect(await screen.findByRole("heading", { name: "Why it scores 42" })).toBeTruthy();
    expect(screen.getByText("It can reach 75 when the unknown wishes hold.")).toBeTruthy();
    expect(screen.getByText("41,6 of 60")).toBeTruthy();
    expect(screen.getByText("not known, up to 33,3")).toBeTruthy();
  });
});

describe("searches", () => {
  it("starts with an invitation, and opens the editor for the first search", async () => {
    const { stored } = fakeApi([]);
    const user = show();
    await user.click(await screen.findByRole("button", { name: "New search" }));
    expect(await screen.findByRole("textbox", { name: "Name of the search" })).toBeTruthy();
    expect(stored[0]?.search.name).toBe("New search");
  });

  it("switches by number, and copies under a free name", async () => {
    const { stored } = fakeApi([search({ name: "A" }), search({ name: "B" })]);
    const user = show();
    await screen.findByText("3 homes");
    await user.keyboard("2");
    expect(window.location.pathname).toBe("/searches/2");
    await user.keyboard("e");
    await user.click(await screen.findByRole("button", { name: "Copy" }));
    await waitFor(() => {
      expect(stored.at(-1)?.search.name).toBe("B, copy");
    });
    expect(window.location.pathname).toBe("/searches/3/edit");
  });

  it("deletes after a question", async () => {
    const { stored } = fakeApi([search({ name: "A" }), search({ name: "B" })]);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const user = show("/searches/2/edit");
    await user.click(await screen.findByRole("button", { name: "Delete" }));
    await waitFor(() => {
      expect(stored.map((one) => one.search.name)).toEqual(["A"]);
    });
  });

  it("imports a search from a file, and refuses another file", async () => {
    const { stored } = fakeApi([]);
    const user = show();
    const input = await screen.findByLabelText("File with a search");
    await user.upload(input, new File(["not a search"], "notes.json", { type: "application/json" }));
    expect((await screen.findByRole("alert")).textContent).toContain("notes.json");
    await user.upload(
      input,
      new File([JSON.stringify(search({ name: "Mine" }))], "a.json", { type: "application/json" }),
    );
    await waitFor(() => {
      expect(stored[0]?.search.name).toBe("Mine");
    });
  });
});

describe("the editor", () => {
  it("downloads the roads that travel times need, with its progress", async () => {
    fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.click(await screen.findByRole("button", { name: "Download the road network" }));
    expect(await screen.findByRole("progressbar", { name: "Download of the road network" })).toBeTruthy();
    expect(screen.getByText(/Builds the network/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Stop" }));
    expect(await screen.findByRole("button", { name: "Download the road network" })).toBeTruthy();
  });

  it("adds a place by its address, a trip to it, and the way back", async () => {
    const { stored, places } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    const add = await screen.findByRole("combobox", { name: "Add a place" });
    expect(screen.queryByRole("button", { name: "Add a trip" })).toBeNull();
    await user.selectOptions(add, "A fixed place, such as work");
    expect(document.activeElement).toBe(screen.getByRole("textbox", { name: "Name of the new place" }));
    await user.keyboard("Office{Tab}{Tab}Prøvegade 1{Tab}8000");
    places.refusal = "The address register does not know this address.";
    await user.keyboard("{Enter}");
    expect(await box("New place").findByText(places.refusal)).toBeTruthy();
    places.refusal = null;
    await user.click(box("New place").getByRole("button", { name: "Find" }));
    expect((await screen.findByRole("group", { name: "Place Office" })).textContent).toContain(
      "Prøvegade 1, 8000",
    );
    expect(screen.getByText("The exported file holds the addresses of your places.")).toBeTruthy();

    await user.click(screen.getByRole("button", { name: "Add a trip" }));
    const trip = box("Trip Home to Office");
    await user.click(trip.getByRole("button", { name: "Bo" }));
    await user.selectOptions(trip.getByRole("combobox", { name: "How" }), "By car");
    await user.click(trip.getByRole("button", { name: "Add the way back" }));
    expect(screen.getByRole("group", { name: "Trip Home to Office, back" })).toBeTruthy();
    const back = box("Trip Home to Office, back");
    expect(back.queryByLabelText("Arrive by, on a normal weekday")).toBeNull();
    await user.selectOptions(back.getByRole("combobox", { name: "How" }), "By public transport");
    const arrive = back.getByLabelText("Arrive by, on a normal weekday");
    expect((arrive as HTMLInputElement).value).toBe("08:00");
    fireEvent.change(arrive, { target: { value: "17:30" } });
    await waitFor(() => {
      expect(stored[0]?.search.travel).toMatchObject({
        places: [{ name: "Office", address: "Prøvegade 1, 8000", point: [10.2, 56.15], kind: null }],
        trips: [
          { stops: ["home", "Office"], people: ["Ea", "Bo"], times_per_week: 5, mode: "car" },
          { stops: ["Office", "home"], people: ["Ea", "Bo"], mode: "transit", arrive_by: "17:30" },
        ],
      });
    });
  });

  it("chooses a place for each home, and warns before a place takes its trips with it", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.selectOptions(await screen.findByRole("combobox", { name: "Add a place" }), "Daycare");
    await user.selectOptions(
      await screen.findByRole("combobox", { name: "Which daycare" }),
      "The best on the way",
    );
    await user.click(screen.getByRole("button", { name: "Add a trip" }));
    const place = box("Place Daycare");
    await user.click(place.getByRole("button", { name: "Remove the place Daycare" }));
    expect(place.getByRole("alert").textContent).toContain("“Home to Daycare” stops here, and goes too");
    await waitFor(() => {
      expect(stored[0]?.search.travel.places[0]).toMatchObject({ kind: "daycare", on_the_way: true });
      expect(stored[0]?.search.travel.trips).toHaveLength(1);
    });
    await user.click(place.getByRole("button", { name: "Remove all" }));
    await waitFor(() => {
      expect(stored[0]?.search.travel).toMatchObject({ places: [], trips: [] });
    });
  });

  it("lets a school be the school of the district of each home, and only a school", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.selectOptions(await screen.findByRole("combobox", { name: "Add a place" }), "Daycare");
    const daycare = await screen.findByRole("combobox", { name: "Which daycare" });
    expect(within(daycare).queryByRole("option", { name: "The school of the district" })).toBeNull();
    await user.selectOptions(screen.getByRole("combobox", { name: "Add a place" }), "School");
    await user.selectOptions(
      await screen.findByRole("combobox", { name: "Which school" }),
      "The school of the district",
    );
    await waitFor(() => {
      expect(stored[0]?.search.travel.places[1]).toMatchObject({
        kind: "school",
        on_the_way: false,
        in_district: true,
      });
    });
  });

  it("asks for the homes again when the road network has arrived", async () => {
    const { roads, evaluated } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.click(await screen.findByRole("button", { name: "Download the road network" }));
    await screen.findByRole("progressbar", { name: "Download of the road network" });
    const before = evaluated.length;
    Object.assign(roads, { download: null, installed: { day: "2026-01-02", size: 1, all_daycares: true } });
    await waitFor(() => {
      expect(evaluated.length).toBeGreaterThan(before);
    });
  });

  it("adds a limit, puts the focus in its field, and stores the value", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await pick(user, "Add a limit", "Price");
    const field = await screen.findByRole("textbox", { name: "Price at most" });
    expect(document.activeElement).toBe(field);
    await user.keyboard("4500000{Enter}");
    expect(await box("Price").findByText("Hides 4")).toBeTruthy();
    expect(document.activeElement).toBe(field);
    await waitFor(() => {
      expect(stored[0]?.search.must[0]?.value).toBe(4_500_000);
    });
    await user.selectOptions(box("Price").getByRole("combobox", { name: "2 not known:" }), "exclude");
    await waitFor(() => {
      expect(stored[0]?.search.must[0]?.if_unknown).toBe("exclude");
    });
  });

  it("adds a wish, sorts by score, and sets weights by keyboard", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await pick(user, "Add a wish", "Living area");
    const best = await screen.findByRole("textbox", { name: "Living area: full points" });
    expect(document.activeElement).toBe(best);
    await user.clear(best);
    await user.type(best, "180{Enter}");
    const wish = box("Wish: Living area");
    wish.getByRole("radio", { name: "3 of 5" }).focus();
    await user.keyboard("{ArrowRight}");
    screen.getByRole("radiogroup", { name: "Weight of the group Home" });
    await waitFor(() => {
      expect(stored[0]?.search).toMatchObject({
        wishes: [{ field: "living_area", ideal: 180, weight: 4 }],
        sort: { field: "score", descending: true },
      });
    });
    await user.click(wish.getByRole("button", { name: "Use a good range" }));
    expect(wish.getByRole("textbox", { name: "Living area: good from" })).toBeTruthy();
    await user.click(wish.getByRole("button", { name: "Remove the wish for Living area" }));
    await waitFor(() => {
      expect(stored[0]?.search).toMatchObject({ wishes: [], sort: { field: "price" } });
    });
  });

  it("asks to collect the regions that are due when the page opens and when the user comes back", async () => {
    const { dueChecks } = fakeApi([search()]);
    show("/searches/1");
    await waitFor(() => {
      expect(dueChecks.count).toBe(1);
    });
    window.dispatchEvent(new Event("visibilitychange"));
    document.dispatchEvent(new Event("visibilitychange"));
    await waitFor(() => {
      expect(dueChecks.count).toBe(2);
    });
  });

  it("reads a search again when the user comes back, so that no change of another page gets lost", async () => {
    const { stored } = fakeApi([search()]);
    show("/searches/1/edit");
    await screen.findByRole("textbox", { name: "We put in" });
    stored[0] = { id: 1, search: search({ name: "Changed elsewhere" }) };
    window.dispatchEvent(new Event("visibilitychange"));
    expect((await screen.findAllByText("Changed elsewhere")).length).toBeGreaterThan(0);
  });

  it("keeps both of two changes that follow each other at once", async () => {
    const { stored } = fakeApi([search()]);
    show("/searches/1/edit");
    const cash = await screen.findByRole("textbox", { name: "We put in" });
    const monthly = await screen.findByRole("textbox", { name: "Per month at most" });
    const change = (field: HTMLElement, value: string) => {
      fireEvent.change(field, { target: { value } });
      fireEvent.blur(field);
    };
    // A browser runs microtasks between two events, but no timer.
    change(cash, "700000");
    await Promise.resolve();
    change(monthly, "20000");
    await waitFor(() => {
      expect(stored[0]?.search.budget).toMatchObject({ cash: 700_000, max_monthly_cost: 20_000 });
    });
  });

  it("sets a budget, and remembers when the user entered the interest rate", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.type(await screen.findByRole("textbox", { name: "We put in" }), "600.000{Enter}");
    expect(box("Interest rate").getByText("From the settings, 1 Jun 2026, bidrag 0,6%")).toBeTruthy();
    expect(box("Tax value of interest").getByText(/above 100.000 kr. \(couple\) a year/)).toBeTruthy();
    const rate = screen.getByRole("textbox", { name: "Interest rate" });
    await user.clear(rate);
    await user.type(rate, "4,125{Enter}");
    expect(box("Interest rate").getByText(/^Entered here/)).toBeTruthy();
    await user.type(screen.getByRole("textbox", { name: "Per month at most" }), "20000{Enter}");
    await waitFor(() => {
      expect(stored[0]?.search.budget).toMatchObject({ cash: 600_000, max_monthly_cost: 20_000 });
    });
    expect(stored[0]?.search.budget.loan.interest_rate).toBe(4.125);
    await user.click(box("Interest rate").getByRole("button", { name: "Use the settings" }));
    await waitFor(() => {
      expect(stored[0]?.search.budget.loan.interest_rate).toBeNull();
    });
  });

  it("chooses a loan type with its own rate, and years without repayment within the rules", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.selectOptions(await screen.findByRole("combobox", { name: "Type" }), "DESTR, short rate");
    const rate = screen.getByRole<HTMLInputElement>("textbox", { name: "Interest rate" });
    expect(rate.value).toBe("3");
    expect(
      box("Interest rate").getByText(/^An example, not a market rate. Enter the rate of today, bidrag/),
    ).toBeTruthy();
    await user.clear(rate);
    await user.type(rate, "2,4{Enter}");
    await waitFor(() => {
      expect(stored[0]?.search.budget.loan).toMatchObject({ type: "destr", interest_rate: 2.4 });
    });
    expect(box("Interest rate").getByRole("button", { name: "Use the example" })).toBeTruthy();
    expect(
      box("Interest-only years").getByText(/^At most 10 years, by the rules of Finans Danmark/),
    ).toBeTruthy();
    const years = screen.getByRole("textbox", { name: "Interest-only years" });
    await user.clear(years);
    await user.type(years, "15{Enter}");
    await waitFor(() => {
      expect(stored[0]?.search.budget.loan).toMatchObject({ type: "destr", interest_only_years: 10 });
    });
    expect(box("Interest-only years").getByText(/counts for the limits and the score/)).toBeTruthy();
    expect(box("Interest rate").getByText(/bidrag 0,9%/)).toBeTruthy();
    // A rate belongs to its type: another type starts from its own rate.
    await user.selectOptions(screen.getByRole("combobox", { name: "Type" }), "Fixed rate");
    await waitFor(() => {
      expect(stored.at(-1)?.search.budget.loan).toMatchObject({ type: "fixed", interest_rate: null });
    });
    expect(rate.value).toBe("4");
  });

  it("reaches the fields of a limit by Tab, and no handles", async () => {
    fakeApi([search({ must: [{ field: "living_area", op: ">=", value: 100, if_unknown: "flag" }] })]);
    const user = show("/searches/1/edit");
    (await screen.findByRole("textbox", { name: "Living area at least" })).focus();
    await user.tab();
    expect(document.activeElement?.getAttribute("aria-label")).toBe("Remove the limit on Living area");
  });

  it("limits a category with buttons", async () => {
    const { stored } = fakeApi([
      search({ must: [{ field: "energy_label", op: "in", value: null, if_unknown: "flag" }] }),
    ]);
    const user = show("/searches/1/edit");
    await screen.findByRole("button", { name: "Show 3 homes" });
    await user.click(box("Energy label").getByRole("button", { name: /^C/ }));
    await user.click(box("Energy label").getByRole("button", { name: /^A/ }));
    await waitFor(() => {
      expect(stored[0]?.search.must[0]?.value).toEqual(["A", "C"]);
    });
  });

  it("builds a region from postcodes and municipalities", async () => {
    const { stored } = fakeApi([search()]);
    const user = show("/searches/1/edit");
    await user.click(await screen.findByRole("button", { name: "Add a region" }));
    const region = box("Region Region 1");
    await user.type(region.getByRole("textbox", { name: "Postcodes" }), "80{Enter}");
    expect(region.getByRole("alert").textContent).toContain("80 is not a postcode");
    await user.clear(region.getByRole("textbox", { name: "Postcodes" }));
    await user.type(region.getByRole("textbox", { name: "Postcodes" }), "8000 8200{Enter}");
    await user.selectOptions(region.getByRole("combobox", { name: "Add a municipality" }), "Horsens");
    await waitFor(() => {
      expect(stored[0]?.search.regions).toEqual([
        { name: "Region 1", postcodes: ["8000", "8200"], municipalities: ["615"], drawing: null },
      ]);
    });
  });

  it("closes with Escape", async () => {
    fakeApi([search()]);
    const user = show("/searches/1/edit");
    await screen.findByRole("button", { name: "Show 3 homes" });
    await user.keyboard("{Escape}");
    expect(window.location.pathname).toBe("/searches/1");
  });
});

it("lists the shortcuts", async () => {
  fakeApi([search()]);
  const user = show();
  await screen.findByText("3 homes");
  await user.keyboard("?");
  expect(screen.getByRole("dialog").textContent).toContain("Move through the homes");
});

it("says so when a home does not exist", async () => {
  fakeApi([search()]);
  show("/searches/1/homes/99");
  expect((await screen.findByRole("alert")).textContent).toContain("There is no such home.");
});

it("sorts the fields of every menu by name, within each section", async () => {
  fakeApi([search()]);
  const user = show("/searches/1/edit");
  // A menu of the page shows the name of a field; the picker also shows its help under it.
  const names = (scope: HTMLElement) =>
    within(scope)
      .getAllByRole("option")
      .map((option) => option.querySelector("b")?.textContent ?? option.textContent);
  const sorted = (all: (string | null)[]) => all.toSorted((a, b) => (a ?? "").localeCompare(b ?? "", "en"));
  const open = async (label: string) => {
    await user.click(await screen.findByRole("button", { name: `${label}…` }));
    return await screen.findByRole("listbox", { name: label });
  };
  const limits = await open("Add a limit");
  expect(names(limits).length).toBeGreaterThan(5);
  for (const group of within(limits).getAllByRole("group"))
    expect(names(group)).toEqual(sorted(names(group)));
  await user.keyboard("{Escape}");
  const wishes = await open("Add a wish");
  const groups = within(wishes).getAllByRole("group");
  expect(groups.length).toBeGreaterThan(1);
  for (const group of groups) expect(names(group)).toEqual(sorted(names(group)));
  await user.keyboard("{Escape}");
  expect(names(screen.getByRole("combobox", { name: "Sort" }))).toEqual(["Tags", ...sorted(names(limits))]);
  await user.keyboard("{Escape}");
  const [nothing, ...rest] = names(await screen.findByRole("combobox", { name: "Group by" }));
  expect([nothing, rest]).toEqual(["Nothing", ["Tags", ...sorted(names(limits))]]);
});

it("keeps the searches apart from the ways to start a new one", async () => {
  fakeApi([search({ name: "East" }), search({ name: "West" })]);
  show();
  const searches = within(await screen.findByRole("navigation", { name: "Searches" }));
  expect(searches.getAllByRole("button", { name: /^(East|West)$/ })).toHaveLength(2);
  expect(searches.getAllByRole("button")).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Import" })).toBeDefined();
});
