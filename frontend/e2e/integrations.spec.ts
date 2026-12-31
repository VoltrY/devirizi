import { expect, test } from "@playwright/test";
import { login, screenshot } from "./helpers";

test("Entegrasyonlar listelenir, aranır ve bağlantılar kapalı görünür", async ({ page }, info) => {
  await login(page, "deniz@kuzeyhan.example");
  const menu = page.getByRole("button", { name: "Menü" });
  if (await menu.isVisible()) await menu.click();
  await page.getByRole("link", { name: "Entegrasyonlar" }).click();
  await expect(page.getByRole("heading", { name: "Entegrasyonlar" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Slack: yakında" })).toBeDisabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  // Her uygulamanın logosu gerçekten yüklenmeli
  const logos = page.locator(".integrations img");
  await expect(logos).toHaveCount(35);
  for (const logo of await logos.all()) {
    await logo.scrollIntoViewIfNeeded();
    await expect.poll(() => logo.evaluate((el: HTMLImageElement) => el.naturalWidth), { message: await logo.getAttribute("src") ?? "" }).toBeGreaterThan(0);
  }
  await page.evaluate(() => window.scrollTo(0, 0));
  await screenshot(page, info.project.name, "entegrasyonlar");
  await page.getByLabel("Uygulama ara").fill("teams");
  await expect(page.locator(".integrations li")).toHaveCount(1);
  await expect(page.locator(".integrations li")).toContainText("Microsoft Teams");
});

test("Sayfa kayarken masaüstünde sol menü yerinde kalır", async ({ page }, info) => {
  test.skip(info.project.name !== "masaustu", "Mobilde menü çekmecedir");
  await login(page, "deniz@kuzeyhan.example");
  await page.goto("/integrations");
  await expect(page.getByRole("heading", { name: "Entegrasyonlar" })).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(100);
  expect((await page.locator("#sidebar").boundingBox())?.y).toBe(0);
  await expect(page.getByRole("button", { name: "Çıkış" })).toBeInViewport();
});
