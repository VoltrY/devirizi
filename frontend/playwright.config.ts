import { defineConfig, devices } from "@playwright/test";

// Testler docker compose ile çalışan gerçek yığına karşı koşar. Her senaryodan önce
// demo verisi yeniden yüklenir; bu yüzden paralel çalışma kapalıdır.
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  fullyParallel: false,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "masaustu", use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 860 } } },
    { name: "mobil", use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } } },
  ],
});
