import { expect, type APIRequestContext } from "@playwright/test";

/**
 * Collects the invented homes, and waits until each home has its text and the look-ups are done.
 *
 * The tests share one server, and many press the button to read a home. So no search reads by itself after this.
 */
export async function collect(request: APIRequestContext) {
  const searches = (await (await request.get("/api/searches")).json()) as { id: number; search: object }[];
  for (const { id, search } of searches) {
    await request.put(`/api/searches/${id}`, { data: { ...search, reads_texts: false } });
  }
  await request.post("/api/collection", { data: {} });
  const isRunning = async () => {
    const answer = await request.get("/api/collection");
    return ((await answer.json()) as { is_running: boolean }).is_running;
  };
  await expect.poll(isRunning, { timeout: 60_000 }).toBe(false);
}
