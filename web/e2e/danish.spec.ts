import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { da } from "../src/texts/da";
import { en } from "../src/texts/en";
import { collect } from "./collect";

/** Where a text did not stay inside the box of its element. */
interface Outside {
  what: string;
  text: string;
}

/** The page in Danish: the walkthrough once at the width of a desktop, and once in a narrow window. */
test("chooses Danish by keyboard and walks through the pages, also in a narrow window", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });

  const search = { name: "Faaborg", regions: [{ name: "Faaborg", postcodes: ["5600"] }] };
  const made = await request.post("/api/searches", { data: search });
  const { id } = (await made.json()) as { id: number };
  // A search without a region covers every collected home, so it needs no collection of its own.
  const withoutRegions = await request.post("/api/searches", { data: { name: "Uden område" } });
  const other = ((await withoutRegions.json()) as { id: number }).id;
  await collect(request);
  const keys = await keysOf(request, { mine: id, other });
  const target = await firstWithoutPhotos(request, id, search);

  await page.goto(`/searches/${id}`);
  await expect(page.getByRole("navigation", { name: en.sidebar.searches, exact: true })).toBeVisible(); // the keys of the page work once the page has mounted

  await test.step("the language choice, once, by keyboard", async () => {
    await page.keyboard.press("b"); // the key keeps the sidebar open, and the choice in it becomes visible
    const choice = page.getByLabel(en.language.label);
    await expect(choice).toBeVisible();
    await choice.focus();
    await page.keyboard.press("d"); // "Dansk" is the only option that starts with d
    await expect(page.getByLabel(da.language.label)).toHaveValue("da");
    await expect(page.getByRole("navigation", { name: da.sidebar.searches, exact: true })).toBeVisible();
    // The keys of the page must not land in the choice, so the walk starts from the page.
    await page.getByRole("heading", { level: 1 }).click();
  });

  await throughThePages(page, { ...keys, target });
  // Danish words are longer than English ones, so the same walkthrough runs in a narrow window.
  await page.setViewportSize({ width: 500, height: 850 });
  await throughThePages(page, { ...keys, target });

  // The test that follows walks through the first search of the tool, so this one takes its own away.
  await request.delete(`/api/searches/${id}`);
  await request.delete(`/api/searches/${other}`);

  expect(errors).toEqual([]);
});

/** The server keeps the choice, and the tests that follow go through the page in English. */
test.afterEach(async ({ request }) => {
  await request.put("/api/language", { data: { code: "en" } });
});

/** The number keys that open the two searches, as the sidebar holds them. */
async function keysOf(request: APIRequestContext, wanted: { mine: number; other: number }) {
  const searches = (await (await request.get("/api/searches")).json()) as { id: number }[];
  const keyOf = (id: number) => {
    const at = searches.findIndex((one) => one.id === id);
    if (at < 0 || at > 8) throw new Error(`the search ${id} has no key of its own`);
    return String(at + 1);
  };
  return { mine: keyOf(wanted.mine), other: keyOf(wanted.other) };
}

/** The place in the list of the first home that has no photos. The page then never asks for the invented photos, which no browser can load. */
async function firstWithoutPhotos(request: APIRequestContext, id: number, search: object) {
  const answer = await request.post(`/api/evaluate?rows=0&search_id=${id}`, { data: search });
  const { order } = (await answer.json()) as { order: number[] };
  for (const [at, home] of order.entries()) {
    if (at === 0) continue; // the walk always opens the list at the second home
    const house = (await (await request.get(`/api/searches/${id}/homes/${home}`)).json()) as {
      photos: unknown[];
    };
    if (house.photos.length === 0) return at;
  }
  throw new Error("no home without photos");
}

/** The searches, the list, the map and a home, in Danish, on whatever width the window has now. */
async function throughThePages(page: Page, keys: { mine: string; other: string; target: number }) {
  await test.step("the searches", async () => {
    const side = page.getByRole("navigation", { name: da.sidebar.searches, exact: true });
    const mine = side.getByRole("button", { name: "Faaborg", exact: true });
    const other = side.getByRole("button", { name: "Uden område", exact: true });
    await expect(mine).toHaveAttribute("aria-current", "true");
    await page.keyboard.press(keys.other);
    await expect(other).toHaveAttribute("aria-current", "true");
    await page.keyboard.press(keys.mine);
    await expect(mine).toHaveAttribute("aria-current", "true");
  });

  await test.step("the list", async () => {
    const homes = page.getByRole("region", { name: da.list.homes, exact: true });
    const heading = homes.getByRole("heading", { level: 1 });
    await expect(heading).toHaveText(/^\d+ /);
    const count = Number.parseInt((await heading.innerText()).split(" ")[0] ?? "", 10);
    await expect(heading).toHaveText(da.list.heading(count, "matches"));
    await expect(homes).toContainText(da.list.collection.from);
    await expect(homes).toContainText(da.inventedSource);
    await expect(page.getByRole("button", { name: da.list.edit, exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: da.list.collection.now, exact: true })).toBeVisible();
    const types = [da.homeTypes.house, da.homeTypes.terraced_house].map((one) => one.toLowerCase());
    await expect(homes.locator(".cards li").first()).toContainText(new RegExp(`, (${types.join("|")}),`));
    await page.keyboard.press("g");
    await expect(homes.locator(".cards li").first()).toBeFocused();
    await page.keyboard.press("j");
    await expect(homes.locator(".cards li").nth(1)).toBeFocused();
  });

  await test.step("the map", async () => {
    const map = page.getByRole("region", { name: da.map.name, exact: true });
    await expect(map).toContainText(da.map.squaresNote);
    await expect(page.getByRole("region", { name: da.map.ofHomes, exact: true })).toHaveAttribute(
      "data-ready",
      "true",
    );
    await expect(page.getByRole("button", { name: da.map.drawRegion, exact: true })).toBeVisible();
    await fitsInItsBox(page);
  });

  await test.step("a home", async () => {
    const homes = page.getByRole("region", { name: da.list.homes, exact: true });
    await page.keyboard.press("g");
    for (let at = 1; at < keys.target; at++) await page.keyboard.press("j");
    const card = homes.locator(".cards li:focus");
    const street = (await card.locator("b").first().innerText()).trim();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("heading", { level: 1, name: street })).toBeVisible();
    await expect(page.getByRole("button", { name: da.home.back, exact: true })).toBeVisible();
    const contents = page.getByRole("navigation", { name: da.home.partsOfPage, exact: true });
    for (const name of [
      da.home.parts.names.theHome,
      da.home.parts.names.risks,
      da.home.parts.names.costs,
      da.home.parts.names.sources,
    ]) {
      await expect(contents.getByRole("link", { name })).toBeVisible();
    }
    await expect(page.getByRole("region", { name: da.home.parts.names.risks, exact: true })).toBeVisible();
    await expect(page.getByRole("region", { name: da.home.parts.names.costs, exact: true })).toBeVisible();
    await expect(page.locator(".key-facts").getByText(da.home.keyFacts.aMonth)).toBeVisible();
    await expect(page.getByRole("region", { name: da.home.maps.with(street), exact: true })).toBeVisible();
    await fitsInItsBox(page);
    await page.keyboard.press("Escape");
    await expect(page.getByRole("region", { name: da.list.homes, exact: true })).toBeVisible();
  });
}

/** No text runs out of its box: the page stays inside the window, and every line stays inside its element. */
async function fitsInItsBox(page: Page) {
  const found = await page.evaluate((): Outside[] => {
    const TOLERANCE = 1.5;
    const outside: Outside[] = [];
    const sidesOf = (element: Element): { left: number; right: number } => {
      let left = Number.POSITIVE_INFINITY;
      let right = Number.NEGATIVE_INFINITY;
      for (const child of element.childNodes) {
        if (child.nodeType !== Node.TEXT_NODE || !child.textContent?.trim()) continue;
        const range = document.createRange();
        range.selectNodeContents(child);
        const box = range.getBoundingClientRect();
        if (box.width === 0 && box.height === 0) continue;
        left = Math.min(left, box.left);
        right = Math.max(right, box.right);
      }
      return { left, right };
    };
    // A row that scrolls sideways holds its items on purpose.
    const scrollsSideways = (element: Element | null): boolean => {
      for (let at = element; at instanceof Element; at = at.parentElement) {
        const style = getComputedStyle(at);
        if (style.overflowX === "auto" || style.overflowX === "scroll") return true;
      }
      return false;
    };
    if (document.documentElement.scrollWidth > window.innerWidth + TOLERANCE)
      outside.push({ what: "the page", text: "is wider than the window" });
    for (const element of document.body.querySelectorAll<HTMLElement>("*")) {
      if (element.closest("select")) continue; // a select draws the words of its choices itself
      const style = getComputedStyle(element);
      if (style.display === "none" || style.visibility === "hidden" || style.clipPath !== "none") continue;
      if (style.textOverflow === "ellipsis") continue; // the page cuts such a text on purpose
      const box = element.getBoundingClientRect();
      if (box.width < 3 || box.height < 3) continue;
      const words = sidesOf(element);
      if (words.right === Number.NEGATIVE_INFINITY) continue;
      const className = typeof element.className === "string" ? element.className : "";
      const what = className ? `${element.tagName}.${className}` : element.tagName;
      const text = (element.textContent ?? "").trim().slice(0, 60);
      if (words.right > box.right + TOLERANCE || words.left < box.left - TOLERANCE)
        outside.push({ what, text });
      else if (
        !scrollsSideways(element) &&
        (words.right > window.innerWidth + TOLERANCE || words.left < -TOLERANCE)
      )
        outside.push({ what: `${what}, outside the window`, text });
    }
    return outside;
  });
  expect(found, found.map((one) => `${one.what}: ${one.text}`).join("\n")).toEqual([]);
}
