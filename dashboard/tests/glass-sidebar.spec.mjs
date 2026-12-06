import { expect, test } from "@playwright/test";

// The glass sidebar is browser-only chrome: it drives the same ?tab= parameter as
// the Radix tabs and keeps its own open/opacity state in localStorage.
test("glass sidebar is open on desktop, hides and restores, and drives ?tab=", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/", { waitUntil: "domcontentloaded" });

  const panel = page.locator("aside.glass-sidebar");
  await expect(panel).toHaveAttribute("data-open", "true");
  await expect(page.getByRole("navigation", { name: "Dashboard sections" })).toBeVisible();

  await page.getByRole("navigation", { name: "Dashboard sections" }).getByRole("button", { name: "Campaign Finance" }).click();
  await expect(page).toHaveURL(/tab=campaign-finance/);
  await expect(page.getByRole("tab", { name: "Campaign Finance" })).toHaveAttribute("aria-selected", "true");

  await page.getByRole("button", { name: "Close navigation" }).click();
  await expect(panel).toHaveAttribute("data-open", "false");
  await expect(panel).toBeHidden();

  await page.keyboard.press("Control+Backslash");
  await expect(panel).toBeVisible();
});

test("glass sidebar opacity is adjustable and remembered", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/", { waitUntil: "domcontentloaded" });

  await page.getByRole("button", { name: "Sidebar settings" }).click();
  const slider = page.getByLabel("Sidebar opacity");
  await slider.fill("50");
  await expect(slider).toHaveAttribute("aria-valuetext", "50%");
  await expect(page.locator("aside.glass-sidebar")).toHaveCSS("--fd-sidebar-opacity", "0.5");

  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem("fd-sidebar:moneysweep-pr")));
  expect(saved.opacity).toBe(0.5);
});

test("glass sidebar is a closed overlay on a phone and closes after choosing a section", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/", { waitUntil: "domcontentloaded" });

  const panel = page.locator("aside.glass-sidebar");
  await expect(panel).toBeHidden();

  await page.getByRole("button", { name: "Open navigation" }).click();
  await expect(panel).toBeVisible();
  await panel.getByRole("button", { name: "Entities", exact: true }).click();
  await expect(page).toHaveURL(/tab=entities/);
  await expect(panel).toBeHidden();
});
