import { expect, test } from "@playwright/test";

import { collect } from "./collect";
import { addField } from "./fields";

/** What travel adds: a place by its address, one that Boligradar chooses, a trip, and homes ranked by time. */
test("a trip ranks the homes by the time that it takes each week", async ({ page, request }) => {
  const search = { name: "Travel", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);

  await page.goto(`/searches/${id}/edit`);
  const travel = page.getByRole("region", { name: "Places and trips" });
  await travel.getByLabel("Add a place").selectOption("fixed");
  await page.keyboard.type("Office");
  await travel.getByLabel("Street and number").fill("Prøvegade 1");
  await travel.getByLabel("Postcode").fill("8000");
  await page.keyboard.press("Enter");
  await expect(travel.getByRole("group", { name: "Place Office" })).toContainText("Prøvegade 1, 8000");
  await travel.getByLabel("Add a place").selectOption({ label: "Daycare" });
  await travel.getByLabel("Which daycare").selectOption({ label: "The best on the way" });

  await travel.getByRole("button", { name: "Add a trip" }).click();
  const trip = travel.getByRole("group", { name: "Trip Home to Office" });
  await trip.getByLabel("Add a stop").selectOption({ label: "Daycare" });
  await trip.getByRole("button", { name: "Add the way back" }).click();
  await expect(travel.getByRole("group", { name: "Trip Home to Office, back" })).toBeVisible();

  await addField(page, "Add a wish", "Weekly travel");
  const homes = page.getByRole("region", { name: "Homes" });
  const minutes = async () => {
    const answer = await request.get(`/api/searches`);
    const stored = ((await answer.json()) as { id: number; search: object }[]).find((one) => one.id === id);
    const ranked = await request.post(`/api/evaluate?search_id=${id}`, { data: stored?.search });
    const { rows, calculates } = (await ranked.json()) as {
      rows: { values: Record<string, number | null> }[];
      calculates: object | null;
    };
    return calculates ? 0 : (rows[0]?.values.weekly_travel ?? 0);
  };
  await expect.poll(minutes, { timeout: 40_000 }).toBeGreaterThan(0);
  await expect(homes.getByRole("heading", { level: 1 })).toContainText("homes");
});
