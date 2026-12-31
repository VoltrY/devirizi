import { expect, test } from "@playwright/test";
import { login, resetDemoData, screenshot } from "./helpers";

test.beforeAll(() => resetDemoData());

test("Senaryo 2: gecikmiş paket ve riskli varlıklar görünür", async ({ page }, info) => {
  const shot = (name: string) => screenshot(page, info.project.name, name);
  await login(page, "deniz@kuzeyhan.example");
  await expect(page.locator(".figures")).toContainText("Gecikmiş devir");
  await expect(page.getByText(/Gecikmiş \(5 gün\)/).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Yüksek riskli varlıklar" })).toBeVisible();

  await page.goto("/notifications");
  await expect(page.getByText(/gecik/i).first()).toBeVisible();

  await page.goto("/assets");
  await page.getByLabel("Risk").selectOption("high");
  await expect(page.locator("tbody tr").first()).toContainText("Yüksek");
  await shot("varliklar-yuksek-risk");
  await page.locator("tbody tr a").first().click();
  await expect(page.getByRole("heading", { name: /Risk:/ })).toBeVisible();
  await shot("varlik-detay");

  await page.goto("/handovers?status=overdue");
  await page.getByLabel("Durum").selectOption("overdue");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.locator("tbody tr a").first().click();
  await expect(page.getByText("Kapatılamaz.")).toBeVisible();
  await shot("gecikmis-devir");
});

test("Ekip üyesi yalnız kendi alanını görür, yetkisiz düğmeler çıkmaz", async ({ page }) => {
  await login(page, "mert@kuzeyhan.example");
  await expect(page.getByRole("link", { name: "Denetim geçmişi" })).toHaveCount(0);
  await page.goto("/assets");
  await expect(page.getByRole("link", { name: "Yeni varlık" })).toHaveCount(0);
  await page.goto("/audit");
  await expect(page.getByRole("alert")).toBeVisible();
});

test("Oturum kapatma sonrası sayfalar girişe döner", async ({ page }) => {
  await login(page, "deniz@kuzeyhan.example");
  if (await page.getByRole("button", { name: "Menü" }).isVisible()) await page.getByRole("button", { name: "Menü" }).click();
  await page.getByRole("button", { name: "Çıkış" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/assets");
  await expect(page).toHaveURL(/\/login/);
});

test("Proje bilgisi eklenir ve tamamlandı işaretlenir", async ({ page }, info) => {
  await login(page, "ece@kuzeyhan.example");
  await page.goto("/projects");
  await page.getByRole("link", { name: "Ödeme Sistemleri ve Mutabakat" }).click();
  await page.getByRole("button", { name: "İş ekle" }).click();
  await page.getByLabel("Başlık *").fill(`E2E iş ${info.project.name}`);
  await page.getByRole("button", { name: "Ekle", exact: true }).click();
  const box = page.getByLabel(`E2E iş ${info.project.name} tamamlandı`);
  await expect(box).toBeVisible();
  await box.click();
  await expect(box).toBeChecked();
  await screenshot(page, info.project.name, "proje-detay");
});
