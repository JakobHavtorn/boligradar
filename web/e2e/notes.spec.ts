import { expect, test } from "@playwright/test";

import { collect } from "./collect";

/** The notes over the results of a search: one line per kind, and the details one click away. */
test("fewer notes over the results of a search", async ({ page, request }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });

  // A region of several postcodes: the notes never grow with their number.
  const search = { name: "Notes", regions: [{ name: "Town", postcodes: ["8000", "8700"] }] };
  const { id } = (await (await request.post("/api/searches", { data: search })).json()) as { id: number };
  await collect(request);
  await page.goto(`/searches/${id}`);

  await test.step("the status is at most three lines, whatever the number of postcodes", async () => {
    await expect(page.getByText(/^Homes from Invented source and Eksempelmægleren, collected/)).toBeVisible();
    // One line per kind of note: the homes without a page at their estate agent, and the coverage.
    await expect(page.locator(".collection .note")).toHaveCount(2);
  });

  await test.step("a home that two indexes miss counts once, and the details name it", async () => {
    const state = (await (await request.get("/api/collection")).json()) as {
      areas: { warnings: { kind: string; homes: string[] }[] }[];
    };
    // The same warning comes from the run of each index; the page counts each home once.
    const homes = new Set(
      state.areas.flatMap((area) =>
        area.warnings.filter((warning) => warning.kind === "no_page").flatMap((warning) => warning.homes),
      ),
    );
    const line = page.getByText(
      homes.size === 1
        ? "1 home has no page at their estate agent"
        : `${homes.size} homes have no page at their estate agent`,
    );
    await expect(line).toBeVisible();
    // The details open by keyboard and name the homes.
    await line.focus();
    await page.keyboard.press("Enter");
    const details = page.locator("details[open] > .note-details");
    await expect(details).toBeVisible();
    for (const home of homes) await expect(details.getByText(home).first()).toBeVisible();
  });

  await test.step("the coverage opens and says what each index shows", async () => {
    const line = page.getByText("What each index shows in 1 region");
    await line.focus();
    await page.keyboard.press("Enter");
    await expect(page.getByText(/for sale: /)).toBeVisible();
  });

  await test.step("on a narrow window, the first results show on the first screen", async () => {
    // A user who has seen the news: the bar of the news is gone, so only the status stands over the
    // results. A fresh page has the folds closed too.
    await request.post(`/api/searches/${id}/seen`);
    await page.reload();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.setViewportSize({ width: 390, height: 660 });
    await page.keyboard.press("t");
    await expect(page.locator("tbody tr").first()).toBeInViewport();
  });

  expect(errors).toEqual([]);
});
