import { expect, test } from "@playwright/test";

import { collect } from "./collect";

/** The overlays of the map: risks and nature around the homes, and the aerial photos. */
test("the map shows overlays of the authorities, by keyboard", async ({ page, request }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });

  const search = { name: "Layers", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  await page.goto(`/searches/${id}`);

  const map = page.getByRole("region", { name: "Map" });
  await expect(map).toBeVisible();
  await map.getByText("Overlays").click();
  const panel = page.getByRole("region", { name: "Overlays" });

  await test.step("each switch says where the data comes from, and its date", () =>
    Promise.all([
      expect(panel).toContainText("Støjkortlægning 2022, Miljøstyrelsen"),
      expect(panel).toContainText("from 2022"),
      expect(panel).toContainText("DKJord, Danmarks Miljøportal"),
      expect(panel).toContainText("the register, which the server asks again about once a week"),
    ]));

  await test.step("the switches work by keyboard", async () => {
    for (const name of ["Noise", "Soil contamination", "Protected nature", "Flooding"]) {
      const box = panel.getByRole("checkbox", { name });
      await box.focus();
      await page.keyboard.press(" ");
      await expect(box).toBeChecked();
    }
  });

  await test.step("the overlays come from this server, which keeps a copy", async () => {
    // The map draws the tiles of the visible area together, as the page asks for them. The shapes
    // come from a zoom where the map shows streets, so the test comes nearer first.
    await map.getByRole("button", { name: "Zoom in" }).click();
    const [noise, soil] = await Promise.all([
      page.waitForResponse(/\/api\/overlays\/noise\/tiles\//),
      page.waitForResponse(/\/api\/overlays\/soil\/shapes\//),
    ]);
    expect(noise.ok()).toBe(true);
    expect(soil.ok()).toBe(true);
  });

  await test.step("the legend explains each mark", () =>
    Promise.all([
      expect(panel.getByText("55–60 dB")).toBeVisible(),
      expect(panel.getByText("V2, documented")).toBeVisible(),
      expect(panel.getByText("Meadow", { exact: true })).toBeVisible(),
    ]));

  await test.step("aerial photos replace the drawn map", async () => {
    await panel.getByRole("checkbox", { name: "Aerial photos" }).check();
    const aerial = await page.waitForResponse(/\/api\/overlays\/aerial\/tiles\//);
    expect(aerial.ok()).toBe(true);
  });

  await test.step("a press on registered land opens the report of DKJord", async () => {
    // The invented area of contaminated land covers the whole town.
    const canvas = page.locator(".map-canvas canvas");
    await canvas.scrollIntoViewIfNeeded();
    const area = await canvas.boundingBox();
    if (!area) throw new Error("the map has no canvas");
    await page.mouse.click(area.x + area.width * 0.45, area.y + area.height * 0.45);
    await expect(page.getByText("Case 101-001: Invented garage")).toBeVisible();
    await expect(page.getByRole("link", { name: "Open the report of DKJord" })).toHaveAttribute(
      "href",
      "https://jord.miljoeportal.dk/report/?elav=2000101&matrnr=1a",
    );
  });

  expect(errors).toEqual([]);
});
