import { expect, type APIRequestContext } from "@playwright/test";

/** Collects the invented homes, and waits until each home has its text and the look-ups are done. */
export async function collect(request: APIRequestContext) {
  await request.post("/api/collection", { data: {} });
  const isRunning = async () => {
    const answer = await request.get("/api/collection");
    return ((await answer.json()) as { is_running: boolean }).is_running;
  };
  await expect.poll(isRunning, { timeout: 60_000 }).toBe(false);
}
