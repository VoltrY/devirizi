import { expect, test } from "@playwright/test";
import { act, itemRow, login, resetDemoData, screenshot } from "./helpers";

const MAIL = "Topluluk kurumsal e-posta hesabı";
const INSTA = "Instagram hesabı @kkyt.official";
const PROJECT = "İletişim ve Sosyal Medya";

test.beforeEach(() => resetDemoData());

test("Senaryo 1: eksik bildirimi, kapanış engeli, yeniden teslim, onaylar, kapanış ve PDF", async ({ page }, info) => {
  const shot = (name: string) => screenshot(page, info.project.name, name);
  const openPackage = async () => {
    await page.goto("/handovers");
    await page.getByRole("link", { name: /DVR-\d{4}-002/ }).click();
    await expect(page.getByRole("heading", { name: /yönetim dönemi devri/ })).toBeVisible();
  };

  await login(page, "ece@kkyt.example");
  await shot("genel-bakis");
  await openPackage();
  await act(page, MAIL, "Teslim beyanı ver");
  await act(page, INSTA, "Teslim beyanı ver");
  await act(page, PROJECT, "Teslim beyanı ver");
  await expect(itemRow(page, PROJECT).getByText("Teslim edilen proje bilgisi")).toBeVisible();

  await login(page, "mert@kkyt.example");
  await openPackage();
  await act(page, MAIL, "Teslimi doğrula");
  await act(page, PROJECT, "Teslimi doğrula");
  await act(page, INSTA, "Eksik bildir", "İki adımlı doğrulama kodları teslim edilmedi");
  await expect(itemRow(page, INSTA).getByText("Eksik", { exact: true })).toBeVisible();
  await shot("devir-eksik");

  await login(page, "deniz@kkyt.example");
  await openPackage();
  await expect(page.getByText("Kapatılamaz.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Paketi kapat" })).toBeDisabled();

  await login(page, "ece@kkyt.example");
  await openPackage();
  await act(page, INSTA, "Düzeltip yeniden teslim et", "Yedek kodlar mühürlü zarfla teslim edildi");
  await expect(itemRow(page, INSTA).locator("td.num").first()).toHaveText("2");

  await login(page, "mert@kkyt.example");
  await openPackage();
  await act(page, INSTA, "Teslimi doğrula");

  await login(page, "selin@kkyt.example");
  await openPackage();
  await act(page, MAIL, "Erişimin kaldırıldığını onayla (manuel)");
  await act(page, INSTA, "Erişimin kaldırıldığını onayla (manuel)");
  await expect(itemRow(page, PROJECT).getByRole("button")).toHaveCount(0);

  await login(page, "can@kkyt.example");
  await openPackage();
  await act(page, INSTA, "Denetçi onayı ver");

  await login(page, "deniz@kkyt.example");
  await openPackage();
  await expect(page.getByText("Kapatılamaz.")).toHaveCount(0);
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Paketi kapat" }).click();
  await expect(page.getByText(/tarihinde Deniz Kaya kapattı/)).toBeVisible();
  await shot("devir-kapali");

  const pdf = await page.request.get(await page.getByRole("link", { name: "PDF raporu" }).getAttribute("href") as string);
  expect(pdf.status()).toBe(200);
  expect(pdf.headers()["content-type"]).toContain("application/pdf");

  await page.goto("/assets");
  await page.getByLabel("Varlık ara").fill("Instagram");
  await expect(page.locator("tbody tr").first()).toContainText("Mert Aydın");
  await page.goto("/projects");
  await expect(page.locator("tbody tr").filter({ hasText: PROJECT })).toContainText("Mert Aydın");
});
