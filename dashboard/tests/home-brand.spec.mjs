import { expect, test } from "@playwright/test";

// Home is browser-only navigation: it returns the dashboard to Contracts.
for (const input of ["mouse", "keyboard"]) {
  test(`Home returns to Contracts by ${input}`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/?tab=entities", { waitUntil: "domcontentloaded" });
    const contracts = page.getByRole("tab", { name: "Contracts", exact: true });
    await expect(page.getByRole("tab", { name: "Entities", exact: true })).toHaveAttribute("aria-selected", "true");
    await expect(contracts).toHaveAttribute("aria-selected", "false");

    const home = page.getByRole("button", { name: "Home", exact: true });
    if (input === "mouse") {
      await home.click();
    } else {
      await home.focus();
      await page.keyboard.press("Enter");
    }

    await expect(contracts).toHaveAttribute("aria-selected", "true");
    await expect(page).not.toHaveURL(/tab=entities/);
  });
}

test("the window title is the display name", async ({ page }) => {
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await expect(page).toHaveTitle("MoneySweep");
});
