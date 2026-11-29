import { defineConfig } from "@playwright/test";

/**
 * The suite targets a running stub. Point PW_BASE_URL at it (default 127.0.0.1:8000,
 * started with `python -m mock_sop_iam` and MOCK_ALLOW_SEED=1). Every test seeds its
 * own fresh fictional tenant through POST /api/dev/seed, so cases never share rows.
 */
export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: "**/*.spec.ts",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [
    ["list"],
    ["html", { outputFolder: "reports/playwright-html", open: "never" }],
    ["json", { outputFile: "reports/playwright-results.json" }],
  ],
  use: {
    baseURL: process.env.PW_BASE_URL || "http://127.0.0.1:8000",
    headless: true,
    viewport: { width: 1440, height: 960 },
    locale: "zh-CN",
    screenshot: "only-on-failure",
  },
});
