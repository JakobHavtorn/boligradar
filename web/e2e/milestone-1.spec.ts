import { execFileSync } from "node:child_process";

import { expect, test, type Page } from "@playwright/test";

import { addField } from "./fields";

/** The path that the user takes through milestone 1, from an empty tool to the news of a later day. */
test("two different searches, from the first region to the news of a later run", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const outside: string[] = [];
  page.on("request", (request) => {
    if (!/^(http:\/\/localhost:|data:|blob:)/.test(request.url())) outside.push(request.url());
  });
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });

  await page.goto("/");
  await test.step("a new region collects its homes", async () => {
    await makeSearch(page, "Jutland", "8000 8700");
  });

  await test.step("budget and limits hide homes", async () => {
    const all = await count(page);
    await fill(page, "We put in", "700000");
    await fill(page, "Per month at most", "20000");
    await expect.poll(() => count(page)).toBeLessThan(all);
    const inBudget = await count(page);
    // The picker says what each field measures, and how many homes it is known for, before the user adds it.
    await page.getByRole("button", { name: "Add a limit…" }).click();
    const list = page.getByRole("listbox", { name: "Add a limit" });
    await page.getByRole("combobox", { name: "Add a limit" }).fill("living area");
    const area = list.getByRole("option", { name: /^Living area/ });
    await expect(area).toContainText("The living area of the home, in m².");
    await expect(area).toHaveAttribute("aria-label", /Known for \d+ of \d+ homes\./);
    await page.getByRole("combobox", { name: "Add a limit" }).press("Enter");
    await fill(page, "Living area at least", "110");
    await expect.poll(() => count(page)).toBeLessThan(inBudget);
  });

  await test.step("wishes rank the homes", async () => {
    for (const wish of ["Living area", "Build year"]) {
      await addField(page, "Add a wish", wish);
    }
    await expect(live(page).getByRole("combobox", { name: "Sort" })).toHaveValue("score");
    await expect.poll(async () => (await scores(page)).length).toBeGreaterThan(3);
    const before = await scores(page);
    expect(before).toEqual([...before].sort((a, b) => b - a));
    await page
      .getByRole("radiogroup", { name: "Weight of the group Condition" })
      .getByRole("radio", { name: "5 of 5" })
      .click();
    await expect.poll(() => scores(page)).not.toEqual(before);
  });

  await test.step("a second search has its own regions, limits and budget", async () => {
    await makeSearch(page, "Funen", "5700");
    await fill(page, "Loan at most", "2000000");
    await expect(live(page).getByRole("heading", { level: 1 })).toHaveText(/^\d+ homes$/);
    await page.getByRole("button", { name: /^Show \d+ homes$/ }).click();
    await expect(page.getByText("loan at most 2.000.000 kr.")).toBeVisible();
    await expect(readyMap(page)).toBeVisible();
    await page.getByRole("button", { name: "Table" }).click();
    await expect(page.locator("tbody tr").first()).toContainText("5700 Svendborg");
    await page.getByRole("navigation", { name: "Searches" }).getByRole("button", { name: "Jutland" }).click();
    await expect(page.getByText("700.000 kr. cash")).toBeVisible();
    await expect(page.locator("tbody tr").first()).toContainText(/8[07]00/);
  });

  await test.step("a hidden home names the limit", async () => {
    const toggle = page.getByRole("button", { name: "Show what the limits hide" });
    await toggle.click();
    await expect(page.locator(".failures li").first()).toHaveText(/ is .+ (over|under) your limit of/);
    await toggle.click();
  });

  await test.step("the page of a home explains it, and keeps notes and assessments", async () => {
    const second = page.locator("tbody tr").nth(1);
    const street = await second.locator("b").first().innerText();
    await second.click();
    await expect(page.getByRole("heading", { level: 1, name: street })).toBeVisible();
    await expect(page.getByRole("heading", { name: /^Why it scores \d+$/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: /kr\. a month$/ })).toBeVisible();
    await page.getByRole("button", { name: "About Price", exact: true }).focus();
    await expect(page.getByRole("tooltip")).toHaveText(/^(Invented source|Eksempelmægleren), read/);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("tooltip")).toBeHidden();
    const contents = page.getByRole("navigation", { name: "Parts of the page" });
    await contents.getByRole("link", { name: "Risks and rules" }).click();
    const risks = page.getByRole("region", { name: "Risks and rules" });
    await expect(risks.getByRole("heading", { name: "Risks and rules" })).toBeInViewport();
    await expect(risks.getByText("Flooding", { exact: true })).toBeVisible();
    // The list marks all parts that the window shows, and only those.
    await expect(contents.getByRole("link", { name: "Risks and rules" })).toHaveClass(/shown/);
    await expect(contents.getByRole("link", { name: "Sources" })).not.toHaveClass(/shown/);
    await page.getByRole("textbox", { name: "Notes" }).fill("Look at the roof");
    const own = page.getByRole("region", { name: "Assessment" });
    await own.getByRole("combobox", { name: "Your name" }).fill("Ea");
    await own.getByRole("radio", { name: "Yes" }).click();
    await own.getByRole("textbox", { name: "What do you think?" }).fill("Bright rooms");
    await own.getByRole("button", { name: "Add assessment" }).click();
    await expect(own.getByRole("article")).toContainText("Bright rooms");
    // The page sends the last change while it closes, so the next one can ask before it has arrived.
    await expect(async () => {
      await page.reload();
      await expect(page.getByRole("textbox", { name: "Notes" })).toHaveValue("Look at the roof");
    }).toPass({ timeout: 20_000 });
    await expect(own.getByRole("article")).toContainText(/Ea\s*Yes/);
    await expect(own.getByRole("combobox", { name: "Your name" })).toHaveValue("Ea");
    await page.getByRole("heading", { level: 1 }).click();
    // The keys need the order of the homes, which loads after the home itself.
    // The registers can answer meanwhile, and then the home has another number than it had in the list.
    const number = page.getByText(/^Number \d+ of/);
    await expect(number).toBeVisible({ timeout: 15_000 });
    const before = Number(/\d+/.exec(await number.innerText())?.[0]);
    await page.keyboard.press("ArrowRight");
    await expect(number).toHaveText(new RegExp(`^Number ${before + 1} of`));
    await page.keyboard.press("Escape");
    await expect(page.locator("tbody tr").nth(before)).toBeFocused();
  });

  await test.step("a later run brings news until the user has seen it", async () => {
    await expect(page.locator(".tag")).toHaveCount(0);
    const data = process.env.BOLIGRADAR_E2E_DATA ?? "";
    execFileSync("uv", ["run", "boligradar", "--data", data, "demo", "--count", "500"], { cwd: ".." });
    await page.reload();
    await expect(page.locator(".tag").first()).toHaveText("New");
    await page.getByRole("button", { name: "Show only these" }).click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(/new or changed homes?$/);
    await page.getByRole("button", { name: "Mark as seen" }).click();
    await expect(page.locator(".tag")).toHaveCount(0);
    await page.reload();
    await expect(page.locator("tbody tr").first()).toBeVisible();
    await expect(page.locator(".tag")).toHaveCount(0);
  });

  await test.step("the map shows the same homes, with streets from the local file", async () => {
    await page.getByRole("button", { name: "Map", exact: true }).click();
    await expect(readyMap(page)).toBeVisible();
    await page.getByRole("button", { name: "Download the map" }).click();
    await expect(page.getByText("Map of 2 Jan 2026")).toBeVisible({ timeout: 20_000 });
    const tile = page.waitForResponse((response) => response.url().includes("/api/map/tiles/20260102/"));
    await page.getByRole("button", { name: "Zoom in" }).click();
    expect((await tile).ok()).toBe(true);
    await page.keyboard.press("g");
    await page.keyboard.press("j");
    const second = live(page).locator("li").nth(1);
    await expect(second).toBeFocused();
    await expect(second).toHaveAttribute("aria-current", "true");
    await page.keyboard.press("Enter");
    await expect(page.getByRole("region", { name: /^Map with / })).toHaveAttribute("data-ready", "true");
  });

  await test.step("a home that two indexes show is one home, until the user takes it apart", async () => {
    const found = await combinedHome(page);
    await page.goto(found.path);
    const listings = page.getByRole("region", { name: "Listings of this home" });
    await expect(listings.getByText(/ shows it too$/).first()).toBeVisible();
    await listings.getByRole("button", { name: "Not the same home" }).first().press("Enter");
    const apart = listings.getByText(/^You keep this home apart from /);
    await expect(apart).toBeVisible();
    const idOf = (path: string) => Number(/\d+$/.exec(path)?.[0]);
    expect(found.homes).toContain(idOf(found.path));
    await apart.getByRole("button").press("Enter");
    await expect(page).not.toHaveURL(new RegExp(`${found.path}$`));
    const other = idOf(new URL(page.url()).pathname);
    expect(found.homes).not.toContain(other);
    // The server reads pages meanwhile, which can change how many homes there are. So this looks at the two.
    const { homes } = await evaluated(page);
    expect(homes).toEqual(expect.arrayContaining([idOf(found.path), other]));
  });

  await test.step("groups stand beside each other, and their homes can be picked", async () => {
    await page.keyboard.press("Escape");
    await expect(readyMap(page)).toBeVisible();
    await page.keyboard.press("s");
    await page.getByRole("combobox", { name: "Compare by" }).selectOption({ label: "Build year" });
    await expect(page.locator(".group")).not.toHaveCount(0);
    await expect(page.locator(".group").first()).toContainText(/\d+ of \d+ homes fit/);
    await fill(page, "Border 1", "1930");
    await expect(page).toHaveURL(/by=build_year&borders=1930/);
    await expect(page.getByRole("heading", { name: "Under 1930" })).toBeVisible();
    await page
      .getByRole("button", { name: /^Show all \d+ in the table$/ })
      .first()
      .click();
    await expect(page.locator("tbody .group-row h2")).toHaveText(["Build year: Under 1930"]);
    await page.getByRole("combobox", { name: "Group by" }).selectOption({ label: "Nothing" });
    await expect(page.locator(".group-row")).toHaveCount(0);
  });

  await test.step("picked homes stand side by side, also after a reload", async () => {
    await page.keyboard.press("g");
    await page.keyboard.press("x");
    await page.keyboard.press("j");
    await page.keyboard.press("x");
    await page.locator("tbody").getByRole("checkbox").nth(2).check();
    await expect(page.getByText("3 homes picked")).toBeVisible();
    await page.getByRole("button", { name: "Map", exact: true }).click();
    await expect(readyMap(page)).toBeVisible();
    const chosen = page.getByRole("group", { name: "Chosen home" });
    await live(page).locator("li").nth(1).focus();
    await chosen.getByRole("button", { name: "Picked", exact: true }).press("Enter");
    await expect(page.getByText("2 homes picked")).toBeVisible();
    await page.keyboard.press("v");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("2 homes side by side");
    await page.reload();
    await expect(page.getByRole("columnheader")).toHaveCount(2);
    await expect(page.getByRole("row", { name: /^Price beside the postcode/ })).toContainText(
      /homes in 8[07]00/,
    );
    await page.getByRole("button", { name: /^Hide the .* equal$/ }).click();
    await page.getByRole("columnheader").first().getByRole("button").first().click();
    await expect(page.getByRole("heading", { name: /^The price beside similar homes/ })).toBeVisible();
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await expect(page.getByText("2 homes picked")).toBeVisible();
    await page.getByRole("button", { name: "Clear" }).click();
    await expect(page.getByText(/homes? picked/)).toHaveCount(0);
    await page.getByRole("button", { name: "Map", exact: true }).click();
  });

  await test.step("a click outside a window closes it, and a click inside does not", async () => {
    await page.getByRole("button", { name: "Keyboard", exact: true }).click();
    const keyboard = page.getByRole("dialog", { name: "Keyboard" });
    await keyboard.click({ position: { x: 5, y: 5 } });
    await expect(keyboard).toBeVisible();
    await page.mouse.click(5, 300);
    await expect(keyboard).toHaveCount(0);
  });

  await test.step("a drawn region counts the homes inside it", async () => {
    await page.keyboard.press("Escape");
    await expect(readyMap(page)).toBeVisible();
    await page.keyboard.press("d");
    await draw(page);
    const panel = page.getByRole("group", { name: "Draw a region" });
    await expect(panel.getByText(/collected homes? (is|are) inside/)).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(panel).toHaveCount(0);

    await page.getByRole("button", { name: "Edit search" }).click();
    await page.getByRole("button", { name: "Draw a region" }).click();
    await draw(page);
    await panel.getByRole("textbox").fill("By hand");
    await page.keyboard.press("Enter");
    const box = page.getByRole("group", { name: "Region By hand" });
    await expect(box.getByText(/^Drawn on the map/)).toBeVisible();
    await expect(box.getByText(/^[1-9]\d* homes$/)).toBeVisible();
  });

  await test.step("an existing search gets apartments only when the user asks for them", async () => {
    const types = page.getByRole("group", { name: "Home types" });
    await expect(types.getByRole("button", { pressed: true })).toHaveText(["House", "Terraced house"]);
    await expect(live(page).getByText(/, apartment,/)).toHaveCount(0);
    await types.getByRole("button", { name: "Apartment" }).press("Space");
    await types.getByRole("button", { name: "House", exact: true }).press("Space");
    await types.getByRole("button", { name: "Terraced house" }).press("Space");
    await expect(
      live(page)
        .getByText(/, apartment,/)
        .first(),
    ).toBeVisible();
    // A search always has a type, so the last one stays.
    await types.getByRole("button", { name: "Apartment" }).press("Space");
    await expect(types.getByRole("button", { pressed: true })).toHaveText(["Apartment"]);

    await live(page).locator("li").first().press("Enter");
    await expect(
      page.getByText(/^Does not apply to this home: Plot; Number of floors; Basement;/),
    ).toBeVisible();
    await expect(page.getByText("Loan of the association (fælleslån)")).toBeVisible();
  });

  expect(outside).toEqual([]);
  expect(errors).toEqual([]);
});

/** The ranked homes beside the open editor. */
const live = (page: Page) => page.getByRole("region", { name: "Homes" });

const readyMap = (page: Page) => page.locator('.map-canvas[data-ready="true"]');

/** The page of a home for which the tool combined the listings of both invented sources. */
const combinedHome = async (page: Page) => {
  const { search, homes } = await evaluated(page);
  const home = await page.evaluate(
    async ([id, all]) => {
      for (const one of all) {
        const house = await (await fetch(`/api/searches/${id}/homes/${one}`)).json();
        if (house.other_listings.some((listing: { combined_from: number | null }) => listing.combined_from)) {
          return one;
        }
      }
      throw new Error("no home has listings of two sources");
    },
    [search, homes] as const,
  );
  return { path: `/searches/${search}/homes/${home}`, homes };
};

/** The first search, with all homes in it. */
const evaluated = (page: Page) =>
  page.evaluate(async () => {
    const [first] = await (await fetch("/api/searches")).json();
    const body = JSON.stringify({ ...first.search, must: [], budget: {} });
    const headers = { "Content-Type": "application/json" };
    const answer = await fetch("/api/evaluate?rows=0", { method: "POST", headers, body });
    return { search: first.id as number, homes: (await answer.json()).order as number[] };
  });

/** Draws a circle around the middle of the map, with one stroke of the mouse. */
async function draw(page: Page) {
  const layer = page.locator(".drawing-layer");
  await expect(layer).toBeVisible();
  const { x, y, width, height } = (await layer.boundingBox()) ?? { x: 0, y: 0, width: 0, height: 0 };
  const at = (turn: number): [number, number] => [
    x + width / 2 + Math.cos(turn) * width * 0.3,
    y + height / 2 + Math.sin(turn) * height * 0.3,
  ];
  await page.mouse.move(...at(0));
  await page.mouse.down();
  for (let turn = 0.2; turn < 6.2; turn += 0.2) await page.mouse.move(...at(turn));
  await page.mouse.up();
}

const count = async (page: Page) =>
  Number.parseInt(await live(page).getByRole("heading", { level: 1 }).innerText(), 10);

const scores = async (page: Page) =>
  (await live(page).locator(".score b").allInnerTexts()).filter((text) => text !== "–").map(Number);

async function fill(page: Page, label: string, value: string) {
  const field = page.getByRole("textbox", { name: label, exact: true });
  await field.fill(value);
  await field.press("Enter");
}

async function makeSearch(page: Page, name: string, postcodes: string) {
  await page.getByRole("button", { name: "New search", exact: true }).first().click();
  await expect(page.getByRole("textbox", { name: "Name of the search" })).toHaveValue("New search");
  await fill(page, "Name of the search", name);
  await page.getByRole("button", { name: "Add a region" }).click();
  await fill(page, "Postcodes", postcodes);
  await expect(
    live(page).getByText(/^Homes from Invented source and Eksempelmægleren, collected/),
  ).toBeVisible({ timeout: 20_000 });
  await expect(live(page).getByRole("heading", { level: 1 })).toHaveText(/^[1-9]\d* homes$/);
}
