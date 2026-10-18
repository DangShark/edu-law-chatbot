import { defineConfig, devices } from "@playwright/test";

if (process.env.V5_LIVE_SMOKE !== "1" || !process.env.V5_SMOKE_OUTPUT) {
  throw new Error("Live v5 smoke requires the authorized diagnostic runner");
}

export default defineConfig({
  testDir: "./live-e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 7_800_000,
  outputDir: `${process.env.V5_SMOKE_OUTPUT}/browser-artifacts`,
  use: { baseURL: "http://127.0.0.1:3117", ...devices["Desktop Chrome"] },
  webServer: {
    command: "npm run dev -- --hostname 127.0.0.1 --port 3117",
    url: "http://127.0.0.1:3117",
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
