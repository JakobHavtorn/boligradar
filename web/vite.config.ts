import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  build: { outDir: "../src/boligradar/app/page", emptyOutDir: true },
  // The API accepts requests from localhost only, so the development page must use its address too.
  server: { proxy: { "/api": { target: "http://localhost:8765" } } },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
    restoreMocks: true,
  },
});
