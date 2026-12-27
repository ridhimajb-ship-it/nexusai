import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 540000,
  expect: { timeout: 120000 },
  reporter: "list",
  use: {
    channel: "msedge",
    headless: true,
    baseURL: "http://127.0.0.1:13000",
    viewport: { width: 1440, height: 950 },
    colorScheme: "light",
    screenshot: "only-on-failure",
  },
});
