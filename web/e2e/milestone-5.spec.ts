import { expect, test } from "@playwright/test";

/** What the model adds. The demo has an invented model, so nothing leaves the computer. */
test("a model reads the text of a home", async ({ page, request }) => {
  const search = { name: "Reading", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await request.post("/api/collection", { data: {} });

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

test("a model reads the homes of a search by itself", async ({ page, request }) => {
  const search = { name: "By itself", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await request.post("/api/collection", { data: {} });
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}`);
  const box = page.getByRole("checkbox", { name: /reads the texts of these homes by itself/ });
  await box.press("Space");
  await expect(box).toBeChecked();
  // The demo has more homes than the daily limit.
  const state = page.getByRole("status").filter({ hasText: "read today" });
  await expect(state).toContainText("50 read today, at most 50 a day. It goes on tomorrow", {
    timeout: 60_000,
  });
  await box.press("Space");
  await expect(box).not.toBeChecked();
});

test("a model answers a question about a home with the numbers of the page", async ({ page, request }) => {
  const search = { name: "Ask", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await request.post("/api/collection", { data: {} });
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/homes/1`);
  const box = page.getByRole("textbox", { name: "Your question" });
  await box.fill("What if we put in 200,000 kr. more?");
  await box.press("Enter");
  const answer = page.getByRole("region", { name: "Ask about this home" });
  await expect(answer.getByText(/^The monthly cost that we know is/)).toBeVisible({ timeout: 30_000 });
  await expect(answer.getByRole("link", { name: "the costs" })).toBeVisible();
  await expect(answer.getByText(/does not know this number: 12,345/)).toBeVisible();
  await answer.getByRole("button", { name: "Add to your questions" }).press("Enter");
  await expect(page.getByRole("checkbox", { name: "Hvor gammelt er vandrøret?" })).toBeVisible();

  // The conversation stays, and the next question goes with it.
  await page.reload();
  await expect(answer.getByRole("heading", { name: "What if we put in 200,000 kr. more?" })).toBeVisible();
  await box.fill("And the roof?");
  await box.press("Enter");
  await expect(answer.getByText("Earlier questions (1)")).toBeVisible();
  await answer.getByRole("button", { name: "Delete this conversation" }).press("Enter");
  await expect(answer.getByRole("heading", { name: "And the roof?" })).toBeHidden();
});

test("the household asks its own question of every home", async ({ page, request }) => {
  const search = { name: "Own question", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await request.post("/api/collection", { data: {} });
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/edit`);
  const section = page.getByRole("region", { name: "Your own questions" });
  await section.getByRole("button", { name: "Add a question" }).press("Enter");
  await page.keyboard.type("Er der et bryggers til hunden?");
  await expect(section.getByRole("status")).toContainText("Boligradar already has: Utility room");
  await section.getByRole("textbox", { name: "A short name for the answer" }).fill("Dog room");
  await page.keyboard.press("Enter");
  await expect(section.getByRole("group", { name: "Question: Dog room" })).toContainText("for a reading");

  // The answer is a field, so it can be a limit.
  await page.getByRole("combobox", { name: "Add a limit" }).selectOption({ label: "Dog room" });
  await expect(page.getByRole("region", { name: "Must have" })).toContainText("Dog room");
  await section.getByRole("button", { name: "Remove the question Dog room" }).press("Enter");
  await expect(section.getByRole("alertdialog")).toContainText("This search uses it: Own question");
  await section.getByRole("button", { name: "Remove it" }).press("Enter");
  await expect(page.getByRole("region", { name: "Must have" })).not.toContainText("Dog room");
});
