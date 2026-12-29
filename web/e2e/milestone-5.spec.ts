import { expect, test } from "@playwright/test";

import { collect } from "./collect";

/** What the model adds. The demo has an invented model, so nothing leaves the computer. */
test("a model reads the text of a home", async ({ page, request }) => {
  const search = { name: "Reading", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);

  const homes = async () => {
    const answer = await request.post(`/api/evaluate?search_id=${id}`, { data: search });
    return ((await answer.json()) as { rows: { id: number }[] }).rows;
  };
  await expect.poll(async () => (await homes()).length, { timeout: 40_000 }).toBeGreaterThan(0);
  const [home] = await homes();

  await page.goto(`/searches/${id}/homes/${home?.id}`);
  await page.getByRole("button", { name: "Model", exact: true }).click();
  await page.getByRole("button", { name: /^Allow this account/ }).click();
  await expect(page.getByText("The model is on.")).toBeVisible();
  await page.keyboard.press("Escape");

  const section = page.getByRole("region", { name: "What the text says" });
  await section.getByRole("button", { name: "Read this home" }).press("Enter");
  await expect(section.locator("q").first()).toBeVisible();
  await expect(section).toContainText("Not in the text:");
});
