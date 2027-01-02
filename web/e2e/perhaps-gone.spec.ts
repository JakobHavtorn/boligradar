import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

import { collect } from "./collect";

/** The mark of a home that the site of its seller no longer shows, while an index still lists it. */
test("perhaps no longer for sale: the mark shows, the page says why, and each search chooses", async ({
  page,
  request,
}) => {
  const search = {
    name: "Apartments",
    regions: [{ name: "Aarhus", postcodes: ["8000"] }],
    home_types: ["apartment"],
  };
  const made = await request.post("/api/searches", { data: search });
  const id = ((await made.json()) as { id: number }).id;
  await collect(request); // the chain has no page for one apartment in both runs, so it gets the mark
  await collect(request);
  const marked = await markedId(request, search);

  await test.step("the list marks the home, and the map says what a pale pin is", async () => {
    await page.goto(`/searches/${id}`);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(/^\d+ homes$/);
    const card = page.locator("li").filter({ hasText: "Perhaps no longer for sale" });
    await expect(card).toHaveCount(1);
    await expect(page.locator(".map-note.map-corner")).toContainText(
      "A pale pin is perhaps no longer for sale.",
    );
  });

  await test.step("the page of the home names the seller, the date and the index that still lists it", async () => {
    await page.goto(`/searches/${id}/homes/${marked}`);
    await expect(page.getByText(/, perhaps no longer for sale/)).toBeVisible();
    const why = page.getByText(/site has no page for this home since/);
    await expect(why).toContainText("Eksempelmægleren's site has no page for this home since");
    await expect(why).toContainText("It is still listed by Invented source.");
  });

  await test.step("the table marks the home too", async () => {
    await page.goto(`/searches/${id}`);
    await page.getByRole("button", { name: "Table", exact: true }).click();
    const row = page.locator("tbody tr").filter({ hasText: "Perhaps no longer for sale" });
    await expect(row).toHaveCount(1);
  });

  await test.step("the search chooses what to do with such homes, and the keys work", async () => {
    await page.goto(`/searches/${id}/edit`);
    const choice = page.getByRole("combobox", { name: "Homes that are perhaps no longer for sale" });
    await expect(choice).toHaveValue("mark");
    await expect(page.getByRole("button", { name: /^Show \d+ homes$/ })).toHaveText(
      new RegExp(`^Show ${await counted(page)} homes$`),
    );
    await choice.focus();
    await page.keyboard.press("ArrowDown"); // "show": the homes stay, without the mark
    await page.keyboard.press("ArrowDown"); // "hide"
    await expect(choice).toHaveValue("hide");
    await expect(page.getByRole("button", { name: /^Show \d+ homes$/ })).toHaveText(
      new RegExp(`^Show ${(await counted(page)) - 1} homes$`),
    );
    await page.keyboard.press("ArrowUp"); // back to "show"
    await expect(choice).toHaveValue("show");
    await page.keyboard.press("ArrowUp"); // "mark" again, the default
    await expect(choice).toHaveValue("mark");
    // The stored search holds the choice of the user, and the homes follow it.
    await choice.selectOption({ label: "hide" });
    const answer = await request.post(`/api/evaluate?search_id=${id}`, {
      data: { ...search, perhaps_gone: "hide" },
    });
    const { order, rows } = (await answer.json()) as { order: number[]; rows: { id: number }[] };
    expect(order).not.toContain(marked);
    expect(rows.every((row) => row.id !== marked)).toBe(true);
  });

  await test.step("the run names the homes that have no page", async () => {
    await page.goto(`/searches/${id}`);
    const notes = page.locator("details.source-notes");
    await notes.locator("summary").click();
    await expect(notes).toContainText(/The site of Eksempelmægleren has no page for \d+ homes?[:.]/);
    await expect(notes).toContainText("Opdigtet Plads 2, st. th., 8000");
  });
});

/** The id of the one home that is perhaps no longer for sale. */
async function markedId(request: APIRequestContext, search: object): Promise<number> {
  const answer = await request.post("/api/evaluate?rows=100", { data: search });
  const rows = ((await answer.json()) as { rows: { id: number; perhaps_gone: boolean }[] }).rows;
  const marked = rows.filter((row) => row.perhaps_gone);
  const [home] = marked;
  if (marked.length !== 1 || home === undefined) {
    throw new Error(`expected one home with the mark, found ${marked.length}`);
  }
  return home.id;
}

/** How many homes the editor counts now. */
async function counted(page: Page): Promise<number> {
  const text = await page.getByRole("button", { name: /^Show \d+ homes$/ }).innerText();
  return Number(/\d+/.exec(text)?.[0]);
}
