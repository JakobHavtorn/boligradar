import { expect, test } from "@playwright/test";

import { collect } from "./collect";

/** One home of each type that milestone 6 adds, from the choice of the type to its costs. */
test("holiday homes, cooperative homes and plots have their own costs", async ({ page, request }) => {
  const search = {
    name: "Other types",
    regions: [{ name: "Aarhus", postcodes: ["8000"] }],
    home_types: ["house"],
  };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);

  const types = [
    { name: "Holiday home", says: "Use of a holiday home", mortgage: "Mortgage, at most 75% of the price" },
    { name: "Cooperative home", says: "Net debt of the association", mortgage: "Mortgage, not for a share" },
    { name: "Plot", says: "A plot without a building", mortgage: "Mortgage, at most 40% of the price" },
  ];
  for (const { name, says, mortgage } of types) {
    await page.goto(`/searches/${id}/edit`);
    const button = page.getByRole("button", { name, exact: true });
    await expect(button).toHaveAttribute("aria-pressed", "false");
    await button.press("Enter");
    await expect(button).toHaveAttribute("aria-pressed", "true");
    const rows = async () => {
      const type = name.toLowerCase().replace(" ", "_");
      const data = { ...search, home_types: [type] };
      // The server can be busy with the collection of the new type, so one answer can take more than 5 s.
      const answer = await request.post(`/api/evaluate?search_id=${id}`, { data, timeout: 20_000 });
      return ((await answer.json()) as { rows: { id: number }[] }).rows;
    };
    await expect.poll(async () => (await rows()).length, { timeout: 40_000 }).toBeGreaterThan(0);
    const [home] = await rows();
    await page.goto(`/searches/${id}/homes/${home?.id}`);
    await expect(page.getByText(`, ${name.toLowerCase()}`).first()).toBeVisible();
    await expect(page.getByText(says, { exact: true })).toBeVisible();
    await page
      .locator("summary")
      .filter({ hasText: /^Loan after tax/ })
      .click();
    await expect(page.getByRole("row", { name: mortgage })).toBeVisible();
  }
});
