import { expect, test } from "@playwright/test";

import { en } from "../src/texts/en";
import { collect } from "./collect";

/** The words of a sentence of the server, as the page shows them in English. */
const write = (sentence: { key: string; values: string[] }) => {
  const template = en.server[sentence.key as keyof typeof en.server];
  return typeof template === "string" ? template : template(...sentence.values);
};

interface Row {
  id: number;
  red_flags: { label: { key: string; values: string[] } }[];
  values: Record<string, number | string | null>;
}

/** What the public registers add to a home, from its warning in the list to its earlier sales. */
test("a home shows its registers, its warning and an earlier sale", async ({ page, request }) => {
  const search = { name: "Registers", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const homes = async () => {
    const answer = await request.post(`/api/evaluate?search_id=${id}`, { data: search });
    return ((await answer.json()) as { rows: Row[] }).rows;
  };
  const warned = (rows: Row[]) => rows.find((row) => row.red_flags.length > 0 && row.values.monthly_cost);
  await expect.poll(async () => warned(await homes())?.id, { timeout: 40_000 }).toBeDefined();
  const home = warned(await homes());
  if (!home) throw new Error("no home has a warning");

  await page.goto(`/searches/${id}/homes/${home.id}`);
  await expect(page.getByText(home.red_flags[0] ? write(home.red_flags[0].label) : "").first()).toBeVisible();
  const risks = page.getByRole("region", { name: "Risks and rules" });
  await expect(risks).not.toContainText("Not checked yet");
  await expect(risks).toContainText("Støjkortlægning 2022");
  await expect(page.getByRole("region", { name: "The home" })).toContainText("Bygnings- og Boligregistret");
  const costs = page.getByRole("region", { name: "Costs" });
  await expect(costs).toContainText("Public valuation");
  await expect(costs.locator("summary").filter({ hasText: /^Heating/ })).toContainText("kr.");

  const sales = page.getByRole("region", { name: "Earlier sales" });
  await sales.getByText("Copy the sales from OIS").click();
  await sales.getByLabel("The page of OIS").fill("Salg\n02-03-2015 1.000.000 kr. Almindelig fri handel");
  await sales.getByRole("button", { name: "Add this sale" }).click();
  await expect(sales).toContainText("the last sale of 2 Mar 2015");
  await expect(sales).toContainText("Prices in this part of the country changed");
  await page.reload();
  await expect(sales).toContainText("1.000.000 kr.");
});
