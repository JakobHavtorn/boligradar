import { expect, test, type APIRequestContext } from "@playwright/test";

import { collect } from "./collect";

/** The user's own marks, from the star to the homes that only the marks keep in sight. */
test("favourites and tags show their homes, also when a limit hides them", async ({ page, request }) => {
  const search = {
    name: "Own marks",
    regions: [{ name: "Aarhus", postcodes: ["8000"] }],
    home_types: ["house"],
  };
  const made = await request.post("/api/searches", { data: search });
  const id = ((await made.json()) as { id: number }).id;
  await collect(request);

  await test.step("the key f stars a home, and the key o chooses the favourites", async () => {
    await page.goto(`/searches/${id}`);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(/^\d+ homes$/);
    await page.keyboard.press("g");
    await page.keyboard.press("f");
    await expect(page.locator(".cards .star-box.on").first()).toBeVisible();
    await expect(page.getByRole("button", { name: "Favourites (1)" })).toBeVisible();
    await page.keyboard.press("o");
    const choice = page.getByRole("combobox", { name: "Show" });
    await expect(choice).toBeFocused();
    await choice.selectOption({ label: "Favourites" });
    await expect(page).toHaveURL(new RegExp(`searches/${id}\\?mark=`));
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("1 home");
  });

  const favourite = await favouriteId(request);
  const chosen = await markedHome(request, id, favourite, search);

  await test.step("a limit that hides the starred home does not hide it here", async () => {
    const tight = { ...search, must: [{ field: "price", op: "<=", value: chosen.price - 1 }] };
    await request.put(`/api/searches/${id}`, { data: tight });
    // The address holds the choice, so the home comes back with the limit that hides it.
    await page.reload();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("1 home");
    await expect(page.locator(".failures li").first()).toHaveText(/ is .+ over your limit of/);
    // Without the mark, the limit hides the home again, and the back button returns to it.
    await page.goBack();
    await expect(page).not.toHaveURL(/mark=/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("0 homes");
    await expect(page.locator(".failures li")).toHaveCount(0);
    await page.getByRole("button", { name: "Favourites (1)" }).press("Enter");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("1 home");
  });

  await test.step("the table groups and sorts by tag", async () => {
    await request.put(`/api/searches/${id}`, { data: search }); // the limit goes
    await page.reload(); // the marked view comes back, and the page reads the search again
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("1 home");
    await page.keyboard.press("t");
    await page.getByRole("combobox", { name: "Group by" }).selectOption({ label: "Tags" });
    await expect(page.getByRole("combobox", { name: "Group by" })).toHaveValue("tag");
    await expect(page.locator("tbody .group-row h2").first()).toHaveText("Favourite");
    await page.getByRole("combobox", { name: "Sort" }).selectOption({ label: "Tags" });
    await expect(page.getByRole("combobox", { name: "Sort" })).toHaveValue("tag");
    await expect(page).toHaveURL(/by=tag/);
  });
});

/** The id of the tag that always exists: the favourite. */
async function favouriteId(request: APIRequestContext): Promise<number> {
  const tags = (await (await request.get("/api/tags")).json()) as {
    tags: { id: number; is_favourite: boolean }[];
  };
  const id = tags.tags.find((one) => one.is_favourite)?.id;
  if (id === undefined) throw new Error("the favourite tag is missing");
  return id;
}

/** The one home that the favourite keeps in sight, with its price. */
async function markedHome(request: APIRequestContext, search: number, tag: number, body: object) {
  const answer = await request.post(`/api/evaluate?rows=1&tag=${tag}&search_id=${search}`, { data: body });
  const rows = ((await answer.json()) as { rows: { values: { price: number } }[] }).rows;
  const price = rows[0]?.values.price;
  if (price === undefined) throw new Error("no home has the favourite");
  return { price };
}
