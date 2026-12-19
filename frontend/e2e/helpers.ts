import { execFileSync } from "node:child_process";
import { expect, type Page } from "@playwright/test";

export const PASSWORD = "Demo1234!";

export function resetDemoData() {
  execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.seed", "--reset"], {
    cwd: "..",
    stdio: "pipe",
  });
}

export async function login(page: Page, email: string) {
  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(PASSWORD);
  await page.getByRole("button", { name: "Giriş yap" }).click();
  await expect(page.getByRole("heading", { name: "Genel bakış" })).toBeVisible();
}

export function itemRow(page: Page, name: string) {
  return page.locator("tbody tr").filter({ has: page.getByRole("link", { name, exact: true }) });
}

export async function act(page: Page, item: string, button: string, note = "") {
  await itemRow(page, item).getByRole("button", { name: button }).click();
  if (note) await page.locator("form.inline-form textarea").fill(note);
  await page.locator("form.inline-form").getByRole("button", { name: "Onayla" }).click();
  await expect(page.locator("form.inline-form")).toHaveCount(0);
}

export async function screenshot(page: Page, project: string, name: string) {
  if (process.env.SCREENSHOTS) {
    await expect(page.getByText("Yükleniyor…")).toHaveCount(0);
    await page.screenshot({ path: `../docs/screenshots/${project}-${name}.png`, fullPage: true });
  }
}
