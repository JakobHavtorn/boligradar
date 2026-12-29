import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { defineConfig } from "@playwright/test";

const PORT = 8766;

// The workers read this file again, so the folder travels to them in the environment.
const data = (process.env.BOLIGRADAR_E2E_DATA ??= mkdtempSync(join(tmpdir(), "boligradar-e2e-")));
// The tests press the button to read a home, so the model must not come first.
writeFileSync(
  join(data, "settings.toml"),
  'people = ["Person 1", "Person 2"]\n[model]\nreadings_per_day = 0\n',
);

/** Runs the built page against the real server, with invented homes in a new data folder. */
export default defineConfig({
  testDir: "e2e",
  outputDir: join(data, "results"),
  // The tests share one server, and the first one starts with an empty tool.
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  // One test follows the whole path, and takes about 25 seconds in CI. Each step has a shorter limit of its own.
  timeout: 90_000,
  use: {
    baseURL: `http://localhost:${PORT}`,
    actionTimeout: 5_000,
    trace: "retain-on-failure",
    // CI installs its own browser. A developer uses the Chrome that is there.
    channel: process.env.CI ? undefined : "chrome",
  },
  webServer: {
    command: `uv run boligradar --data "${data}" serve --demo --port ${PORT}`,
    cwd: "..",
    port: PORT,
    reuseExistingServer: false,
  },
});
