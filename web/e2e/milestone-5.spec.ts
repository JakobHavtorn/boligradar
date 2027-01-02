import { expect, test } from "@playwright/test";

import { collect } from "./collect";
import { addField } from "./fields";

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
  await page.getByRole("radio", { name: /a second one/ }).press("Space");
  await page.getByRole("button", { name: /^Allow this account/ }).click();
  await expect(page.getByText("The model is on, with a second one.")).toBeVisible();
  await page.keyboard.press("Escape");

  const section = page.getByRole("region", { name: "What the texts, the photos and the reports say" });
  const proof = section.getByText("Each fact with the evidence behind it");
  await section.getByRole("button", { name: /^Read this home/ }).press("Enter");
  await proof.click();
  await expect(section.locator("q").first()).toBeVisible();
  await expect(section).toContainText("The sources do not state:");
});

test("a model looks at the photos for what the text leaves out", async ({ page, request }) => {
  const search = { name: "Photos", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  // Some homes of the demo have no photos, and another test can have read the first ones.
  const withPhotos = async () => {
    const answer = await request.post(`/api/evaluate?search_id=${id}`, { data: search });
    const { rows } = (await answer.json()) as { rows: { id: number }[] };
    for (const { id: home } of rows.toReversed()) {
      const house = (await (await request.get(`/api/searches/${id}/homes/${home}`)).json()) as {
        home_type: string;
        reading: { read: string | null; news: string[] };
      };
      if (house.home_type === "house" && (house.reading.read === null || house.reading.news.length > 0))
        return home;
    }
    return 0;
  };
  await expect.poll(withPhotos, { timeout: 40_000 }).toBeGreaterThan(0);
  await page.goto(`/searches/${id}/homes/${await withPhotos()}`);

  const section = page.getByRole("region", { name: "What the texts, the photos and the reports say" });
  const proof = section.getByText("Each fact with the evidence behind it");
  // It waits for the state of the model, and a press before that does nothing.
  const read = section.getByRole("button", { name: /^Read this home/ });
  await expect(read).toBeEnabled();
  await read.press("Enter");
  await proof.click();
  const fact = section.getByRole("row", { name: /State of the kitchen/ });
  await expect(fact).toContainText("Good", { timeout: 20_000 });
  // The picture comes from this computer, and it has loaded.
  const picture = fact.getByRole("img");
  await expect(picture).toHaveAttribute("src", /^\/api\/photos\//);
  await expect.poll(() => picture.evaluate((one: HTMLImageElement) => one.naturalWidth)).toBeGreaterThan(0);

  await fact.getByRole("button", { name: "Correct State of the kitchen" }).press("Enter");
  await fact.getByRole("button", { name: "Worn" }).press("Enter");
  await expect(section.getByRole("table").last()).toContainText("Worn");

  await section.getByRole("button", { name: /^Label this home/ }).press("Enter");
  const part = page.getByRole("region", { name: "The texts, the photos and the findings" });
  await expect(part.getByRole("img").first()).toBeVisible();
  await part.getByRole("combobox", { name: "State of the kitchen" }).selectOption({ index: 3 });
  await part.getByRole("button", { name: "Save this label" }).press("Enter");
  await expect(part.getByRole("row", { name: /State of the kitchen/ })).toContainText("Different");
  await page.keyboard.press("Escape");
  await expect(section).toBeVisible();
});

/** One page with this text, as a small PDF file. */
function report(text: string): Buffer {
  const content = `BT /F1 11 Tf 40 780 Td (${text}) Tj ET`;
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${content.length} >>\nstream\n${content}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  const body = objects.map((one, at) => `${at + 1} 0 obj\n${one}\nendobj\n`).join("");
  return Buffer.from(`%PDF-1.4\n${body}trailer << /Size 6 /Root 1 0 R >>\n%%EOF`, "latin1");
}

test("a condition report gives a warning with its page", async ({ page, request }) => {
  const search = { name: "Report", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });
  const homes = async () => {
    const answer = await request.post(`/api/evaluate?search_id=${id}`, { data: search });
    return ((await answer.json()) as { rows: { id: number }[] }).rows;
  };
  await expect.poll(async () => (await homes()).length, { timeout: 40_000 }).toBeGreaterThan(0);
  const home = (await homes()).at(-1);

  await page.goto(`/searches/${id}/homes/${home?.id}`);
  const section = page.getByRole("region", { name: "Documents" });
  await expect(section).toContainText("Serious remarks are not checked");
  await expect(section).toContainText("can name people");
  const buffer = report("Undertag. K3. Der er flere huller mod syd, og vandet kan komme ind.");
  await section
    .getByLabel("Add a PDF file")
    .setInputFiles({ name: "rapport.pdf", mimeType: "application/pdf", buffer });
  // The model is on, so it reads the report without a press.
  await expect(section.getByRole("listitem")).toContainText("K3: critical", { timeout: 30_000 });
  await expect(section.getByRole("link", { name: "Page 1" })).toHaveAttribute("href", /#page=1$/);
  await expect(page.getByRole("list", { name: "Warnings" })).toContainText("Serious remarks.");

  page.once("dialog", (dialog) => void dialog.accept());
  await section.getByRole("button", { name: "Remove rapport.pdf" }).press("Enter");
  await expect(section.getByRole("link", { name: "rapport.pdf" })).toHaveCount(0);
});

test("a model reads the homes of a search by itself", async ({ page, request }) => {
  const search = { name: "By itself", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/edit`);
  const box = page.getByRole("checkbox", { name: /reads the texts of these homes by itself/ });
  await box.press("Space");
  await expect(box).toBeChecked();
  await page.goto(`/searches/${id}`);
  // The demo has more homes than the daily limit.
  const state = page.getByRole("status").filter({ hasText: "read today" });
  await expect(state).toContainText("50 read today, at most 50 today. It continues tomorrow", {
    timeout: 60_000,
  });
  await expect(page.getByRole("button", { name: "Read 50 more today" })).toBeVisible();
  await page.goto(`/searches/${id}/edit`);
  await box.press("Space");
  await expect(box).not.toBeChecked();

  // What a model read can be a limit, and a hidden home says which one it was.
  await page.goto(`/searches/${id}/edit`);
  await addField(page, "Add a limit", "Roof replaced");
  await page.getByRole("textbox", { name: "Roof replaced at least" }).fill("2015");
  await page.getByRole("button", { name: /^Show \d+ homes$/ }).press("Enter");
  await page.getByRole("button", { name: "Show what the limits hide" }).press("Enter");
  await expect(page.locator(".failures li").first()).toHaveText(
    /^Roof replaced is 20\d\d.+your limit of 2015/,
  );
});

test("a model answers a question about a home with the numbers of the page", async ({ page, request }) => {
  const search = { name: "Ask", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/homes/1`);
  const street = await page.getByRole("heading", { level: 1 }).innerText();
  await page.keyboard.press("a");
  const box = page.getByRole("textbox", { name: "Your question" });
  await expect(box).toBeFocused();
  await box.fill("What if we put in 200,000 kr. more?");
  await box.press("Enter");
  const answer = page.getByRole("region", { name: street, exact: true });
  await expect(answer.getByText(/^The monthly cost that we know is/)).toBeVisible({ timeout: 30_000 });
  await answer.getByRole("button", { name: "Source: Costs" }).first().press("Enter");
  await answer.getByRole("link", { name: "The costs" }).press("Enter");
  await expect(page.getByRole("heading", { name: "Costs", exact: true })).toBeInViewport();
  await expect(answer).toBeVisible();
  await expect(answer.getByRole("note", { name: "In doubt" })).toContainText(/does not know .*12,345/);
  await expect(answer.getByRole("heading", { level: 4, name: "What we do not know" })).toBeVisible();
  await expect(answer.getByRole("region", { name: "Table: A month" }).getByRole("row")).toHaveCount(2);
  await answer.getByRole("button", { name: "Add to your questions" }).press("Enter");
  await expect(page.getByRole("checkbox", { name: "Hvor gammelt er vandrøret?" })).toBeVisible();

  // The conversation stays, and the next question goes with it.
  await page.reload();
  await expect(answer.getByRole("heading", { name: "What if we put in 200,000 kr. more?" })).toBeVisible();
  await answer.getByRole("button", { name: "How old is the kitchen?" }).press("Enter");
  await expect(answer.getByRole("heading", { level: 3 })).toHaveText([
    "What if we put in 200,000 kr. more?",
    "How old is the kitchen?",
  ]);
  await answer.getByRole("button", { name: "Delete this conversation" }).press("Enter");
  await expect(answer.getByRole("heading", { name: "How old is the kitchen?" })).toBeHidden();
});

test("a conversation stays with its home, and its answer waits in the sidebar", async ({ page, request }) => {
  const search = { name: "Chat box", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/homes/1`);
  const title = page.getByRole("heading", { level: 1 });
  const first = await title.innerText();
  await page.getByRole("button", { name: "Ask about this home" }).press("Enter");
  await expect(page.getByRole("textbox", { name: "Your question" })).toBeFocused();
  await page.keyboard.type("Is it next to a park?");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: `${first}, the model answers` })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Ask about this home" })).toBeFocused();
  await page.getByRole("button", { name: `${first}, new answer` }).press("Enter", { timeout: 30_000 });
  const box = page.getByRole("region", { name: first, exact: true });
  await expect(box.getByRole("heading", { name: "Is it next to a park?" })).toBeVisible();

  // A click on the page leaves the box open, and so does another home.
  await title.click();
  await page.goto(`/searches/${id}/homes/2`);
  await expect(title).not.toHaveText(first);
  const second = await title.innerText();
  await expect(box).toContainText(`The page shows ${second}`);
  await box.getByRole("button", { name: `Ask about ${second}` }).press("Enter");
  await expect(page.getByRole("region", { name: second, exact: true })).toBeVisible();
  await expect(box).toBeHidden();

  // The box stands on the page, and the page scrolls far enough to show its end above the box.
  await page.evaluate(() => {
    window.scrollTo({ top: document.body.scrollHeight, behavior: "instant" });
  });
  const end = await page.getByRole("region", { name: "Sources" }).boundingBox();
  const top = (await page.getByRole("region", { name: second, exact: true }).boundingBox())?.y ?? 0;
  expect((end?.y ?? 0) + (end?.height ?? 0)).toBeLessThanOrEqual(top);
});

test("the household asks its own question of every home", async ({ page, request }) => {
  const search = { name: "Own question", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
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
  await addField(page, "Add a limit", "Dog room");
  await expect(page.getByRole("region", { name: "Must have" })).toContainText("Dog room");
  await section.getByRole("button", { name: "Remove the question Dog room" }).press("Enter");
  await expect(section.getByRole("alertdialog")).toContainText("This search uses it: Own question");
  await section.getByRole("button", { name: "Remove it" }).press("Enter");
  await expect(page.getByRole("region", { name: "Must have" })).not.toContainText("Dog room");
});

test("a description becomes limits and wishes", async ({ page, request }) => {
  const created = await request.post("/api/searches", { data: { name: "Described" } });
  const { id } = (await created.json()) as { id: number };
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/edit`);
  const box = page.getByRole("region", { name: "Describe the home" });
  await box
    .getByRole("textbox")
    .fill("A charming home near Aarhus of at least 120 m², with room for an office, close to a station");
  await box.getByRole("button", { name: "Suggest limits and wishes" }).press("Enter");
  await box.getByRole("checkbox", { name: /Living area at least 120 m²/ }).press("Space");
  await box.getByRole("checkbox", { name: /Home office: yes/ }).press("Space");
  await expect(box).toContainText("“near Aarhus”: use Regions");
  await box.getByRole("button", { name: "Add 2 to the search" }).press("Enter");
  await expect(page.getByRole("region", { name: "Must have" })).toContainText("Living area");
  await expect(page.getByRole("region", { name: "Nice to have" })).toContainText("Home office");
  await expect(page.getByRole("group", { name: "Wish: Distance to station" })).toBeHidden();
});

test("a page for a viewing opens, and its questions join the list", async ({ page, request }) => {
  const created = await request.post("/api/searches", { data: { name: "Viewing" } });
  const { id } = (await created.json()) as { id: number };
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}/homes/1`);
  const section = page.getByRole("region", { name: "Prepare a viewing" });
  const prepare = section.getByRole("button", { name: "Prepare a viewing" });
  await expect(prepare).toBeEnabled();
  await prepare.press("Enter");
  await expect(section).toContainText("2 questions");
  await expect(page.getByRole("region", { name: "Your notes" })).toContainText("Hvornår er taget skiftet?");

  const opened = page.waitForEvent("popup");
  await section.getByRole("link", { name: "Open the page to print it" }).press("Enter");
  const sheet = await opened;
  await expect(sheet.getByRole("heading", { name: "Questions for the agent" })).toBeVisible();
  await expect(sheet.locator("body")).toContainText("When was the roof replaced?");
});

test("the open questions become a Danish email to the shop that sells the home", async ({
  page,
  request,
}) => {
  const search = { name: "Questions", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await collect(request);
  const homes = async () => {
    const answer = await request.post(`/api/evaluate?search_id=${id}`, { data: search });
    return ((await answer.json()) as { rows: { id: number }[] }).rows;
  };
  await expect.poll(async () => (await homes()).length, { timeout: 40_000 }).toBeGreaterThan(0);

  // A home of the invented chain names its shop, with an address of its own. A home of the invented
  // single-office agent has neither, so its draft names no recipient.
  const listingOf = async (home: number) =>
    (
      (await (await request.get(`/api/searches/${id}/homes/${home}`)).json()) as {
        listing: { email: string | null; shop: string | null };
      }
    ).listing;
  const rows = await homes();
  const listings = new Map<number, { email: string | null; shop: string | null }>();
  for (const row of rows) listings.set(row.id, await listingOf(row.id));
  const [shopHome, listing] = [...listings.entries()].find(([, one]) => one.email) ?? [];
  const ownHome = [...listings.keys()].find((one) => !listings.get(one)?.email);

  // The email goes to the shop that handles the sale, and the note names it.
  await page.goto(`/searches/${id}/homes/${shopHome}`);
  const notes = page.getByRole("region", { name: "Your notes" });
  const question = notes.getByRole("textbox", { name: "New question" });
  await question.fill("How old is the roof?");
  await question.press("Enter");
  const mail = notes.getByRole("link", { name: "Write to the agent" });
  const params = new URL((await mail.getAttribute("href")) ?? "").searchParams;
  expect(params.get("subject")).toContain("Spørgsmål til ");
  expect(params.get("body")).toContain("\n1. How old is the roof?");
  // The address of the draft is the address of the shop, never the head office of the chain.
  expect(new URL((await mail.getAttribute("href")) ?? "").pathname).toBe(listing?.email);
  if (listing?.shop) {
    await expect(notes.getByText(new RegExp(`to ${listing.shop}`))).toBeVisible();
  }
  await expect(notes.getByText(/Boligradar sends nothing/)).toBeVisible();

  // Without a shop and without a general address, the email opens with no recipient, and the note says why.
  await page.goto(`/searches/${id}/homes/${ownHome}`);
  const without = page.getByRole("region", { name: "Your notes" });
  await without.getByRole("textbox", { name: "New question" }).fill("How old is the roof?");
  await without.getByRole("textbox", { name: "New question" }).press("Enter");
  const empty = new URL(
    (await without.getByRole("link", { name: "Write to the agent" }).getAttribute("href")) ?? "",
  ).searchParams;
  expect(empty.get("subject")).toContain("Spørgsmål til ");
  await expect(without.getByText(/we know no address of the shop that sells this home/)).toBeVisible();
  await expect(without.getByRole("link", { name: "Open the listing" })).toBeVisible();

  await without.getByRole("checkbox", { name: "How old is the roof?" }).press("Space");
  await expect(without.getByRole("link", { name: "Write to the agent" })).toBeHidden();
});

test("a question about all homes gives links, and picks homes to compare", async ({ page, request }) => {
  const search = { name: "All homes", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  const { account } = (await (await request.get("/api/model")).json()) as { account: object };
  await request.put("/api/model/consent", { data: account });

  await page.goto(`/searches/${id}`);
  await page.getByRole("button", { name: "Ask about these homes" }).press("Enter");
  const box = page.getByRole("region", { name: "All homes" });
  await box.getByRole("textbox", { name: "Your question" }).fill("Which are the largest?");
  await box.getByRole("textbox", { name: "Your question" }).press("Enter");
  const homes = box.getByRole("list", { name: "Homes in this answer" });
  await expect(homes.getByRole("listitem")).toHaveCount(3, { timeout: 30_000 });
  await expect(box.getByRole("note")).toContainText("named a home that it did not find in this search");
  await expect(box).toContainText(/Roof replaced: known for \d+ of \d+ homes/);
  const table = box.getByRole("region", { name: "Table of homes" });
  await expect(table.getByRole("row")).toHaveCount(4);
  await homes.getByRole("button").nth(0).press("Enter");
  await homes.getByRole("button").nth(1).press("Enter");
  await expect(page.getByText("2 homes picked")).toBeVisible();
  await box.getByRole("button", { name: "Show these homes on the map" }).press("Enter");
  await expect(page.getByRole("heading", { name: "3 homes" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Map of the homes" })).toHaveAttribute("data-ready", "true");
  await page.getByRole("button", { name: "Show all homes" }).press("Enter");
  await expect(page.getByRole("heading", { name: "3 homes" })).toBeHidden();

  await box.getByRole("link").first().press("Enter");
  await expect(page).toHaveURL(new RegExp(`/searches/${id}/homes/\\d+$`));
  await page.goBack();
  await expect(box.getByRole("heading", { name: "Which are the largest?" })).toBeVisible();
});

test("the user chooses the widths, and the map keeps its place", async ({ page, request }) => {
  const search = { name: "Widths", regions: [{ name: "Aarhus", postcodes: ["8000"] }] };
  const created = await request.post("/api/searches", { data: search });
  const { id } = (await created.json()) as { id: number };
  await page.setViewportSize({ width: 1300, height: 800 });
  await page.goto(`/searches/${id}`);
  const homes = page.getByRole("region", { name: "Homes", exact: true });
  const map = page.getByRole("region", { name: "Map", exact: true }).first();
  const widthOf = async (part: typeof map) => Math.round((await part.boundingBox())?.width ?? 0);
  await expect.poll(() => widthOf(homes)).toBe(340);
  await page.getByRole("separator", { name: "Width of the homes" }).press("ArrowRight");
  await expect.poll(() => widthOf(homes)).toBe(356);

  // Over the page, the sidebar moves nothing. Kept open, it takes its width from the page.
  const sidebar = page.getByRole("banner");
  const before = await widthOf(map);
  await sidebar.hover({ position: { x: 20, y: 300 } });
  await expect.poll(() => widthOf(sidebar)).toBe(224);
  expect(await widthOf(map)).toBe(before);
  await page.mouse.move(700, 300);
  await expect.poll(() => widthOf(sidebar)).toBe(52);
  await page.keyboard.press("b");
  await expect.poll(() => widthOf(map)).toBe(before - 172);

  await page.keyboard.press("a");
  await page.getByRole("button", { name: "Show as a column" }).press("Enter");
  const edge = page.getByRole("separator", { name: "Width of the conversation" });
  await expect.poll(() => widthOf(page.getByRole("region", { name: "Widths" }))).toBe(420);
  for (let presses = 0; presses < 30; presses++) await edge.press("ArrowLeft");
  expect(await widthOf(map)).toBeGreaterThanOrEqual(240);
  await page.reload();
  await expect.poll(() => widthOf(sidebar)).toBe(224);

  await page.getByRole("button", { name: "Close this conversation" }).press("Enter");
  await page.setViewportSize({ width: 400, height: 800 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(400);
});
