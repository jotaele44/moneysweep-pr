import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

function findRepositoryRoot(start) {
  let current = start;
  while (current !== path.dirname(current)) {
    if (fs.existsSync(path.join(current, ".federation", "gui-capabilities.json"))) {
      return current;
    }
    current = path.dirname(current);
  }
  throw new Error("Could not locate .federation/gui-capabilities.json");
}

const here = path.dirname(fileURLToPath(import.meta.url));
const repositoryRoot = findRepositoryRoot(here);
const manifest = JSON.parse(
  fs.readFileSync(
    path.join(repositoryRoot, ".federation", "gui-capabilities.json"),
    "utf8",
  ),
);

const routes = [
  ...new Set(
    manifest.capabilities
      .filter(
        (capability) =>
          capability.status === "active" && capability.classification !== "internal",
      )
      .flatMap((capability) => capability.frontend?.e2e_routes ?? []),
  ),
].sort();

test("manifest exposes at least one active GUI route", () => {
  expect(routes.length).toBeGreaterThan(0);
});

for (const route of routes) {
  test(`GUI route ${route} is rendered and discoverable`, async ({ page }) => {
    const runtimeFailures = [];
    page.on("pageerror", (error) => {
      runtimeFailures.push(`page error: ${error.message}`);
    });
    page.on("response", (response) => {
      if (response.status() >= 500) {
        runtimeFailures.push(`${response.status()} ${response.url()}`);
      }
    });

    if (route !== "/") {
      await page.goto("/", { waitUntil: "domcontentloaded" });
      const link = page.locator(`a[href="${route}"]`).first();
      await expect(
        link,
        `No clickable GUI navigation reaches ${route}`,
      ).toBeVisible();
      await link.click();
      await expect(page).toHaveURL(new RegExp(`${route.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}/?$`));
    } else {
      await page.goto(route, { waitUntil: "domcontentloaded" });
    }

    await expect(page.locator("#root")).toBeVisible();
    if (route === "/") {
      await page.getByRole("tab", { name: "Campaign Finance" }).click();
      await expect(page.getByLabel("Campaign-finance view")).toBeVisible();
      await expect(page.getByText(/campaign-finance (?:contributions|datasets)/i).first()).toBeVisible();
    }
    await page.waitForTimeout(750);
    await expect(page.locator("body")).not.toContainText(
      /(?:something broke while rendering|page\s+not\s+found|route\s+not\s+found|404\s*—?\s*not\s+found)/i,
    );
    expect(runtimeFailures, runtimeFailures.join("\n")).toEqual([]);
  });
}

// Data-first keyboard parity: load the real canonical tables, reach their
// first sortable header by Tab, and exercise both native activation keys.
for (const width of [390, 1440]) {
  for (const table of [
    { tab: "contracts", region: "Contracts table", previous: "Filter contracts by awarding agency", label: "Contract" },
    { tab: "entities", region: "Entities table", previous: "Filter by entity type", label: "Name" },
  ]) {
    test(`keyboard sorting reaches the ${table.tab} table at ${width}px`, async ({ page }, testInfo) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(`/?tab=${table.tab}`, { waitUntil: "domcontentloaded" });
      const region = page.getByRole("group", { name: table.region });
      const cells = region.locator("tbody tr td:first-child");
      await expect.poll(() => cells.count()).toBeGreaterThan(1);
      const initial = await cells.allTextContents();
      const ascending = [...initial].sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase()));
      expect(new Set(initial).size).toBeGreaterThan(1);
      const header = region.getByRole("columnheader", { name: table.label, exact: true });
      await expect(header).toHaveAttribute("aria-sort", "none");
      await page.getByLabel(table.previous, { exact: true }).focus();
      await page.keyboard.press("Tab");
      await page.screenshot({ path: testInfo.outputPath("keyboard-focus.png") });

      const control = header.getByRole("button", { name: table.label, exact: true });
      await expect(control).toBeFocused();
      expect(await control.evaluate((el) => el.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
      expect(await control.evaluate((el) => getComputedStyle(el).outlineStyle)).not.toBe("none");
      await page.keyboard.press("Space");
      await expect(header).toHaveAttribute("aria-sort", "ascending");
      await expect.poll(() => cells.allTextContents()).toEqual(ascending);
      await page.keyboard.press("Enter");
      await expect(header).toHaveAttribute("aria-sort", "descending");
      await expect.poll(() => cells.allTextContents()).toEqual([...ascending].reverse());
      await page.screenshot({ path: testInfo.outputPath("keyboard-sorted.png") });
      await control.click();
      await expect(header).toHaveAttribute("aria-sort", "ascending");
      await expect.poll(() => cells.allTextContents()).toEqual(ascending);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    });
  }
}

for (const width of [390, 1440]) {
  test(`activity timeline and queue use validated internal links (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    // Synthetic, per-browser event only. No app/backend mutation or real activity evidence.
    await page.addInitScript(() => {
      const event = {
        schema: 'PROGRAM_ACTIVITY_EVENT/v1', eventId: 'qa-link', producerId: 'moneysweep-pr',
        functionId: 'money-entity', eventType: 'RUNTIME_STATE', title: 'QA entity link',
        detail: 'Synthetic navigation fixture', category: 'QA', state: 'NEXT', priority: 1,
        scheduledAt: null, observedAt: new Date().toISOString(), canonicalRoute: '/?tab=entities',
        provenance: { sourceId: 'qa-local', sourceType: 'SYNTHETIC_TEST' }, source: 'LIVE',
      }
      localStorage.setItem('federation.programActivity.v1.moneysweep-pr', JSON.stringify([
        event, { ...event, eventId: 'qa-invalid', functionId: 'qa-invalid', title: 'QA rejected link', canonicalRoute: '/\\outside.example' },
      ]))
    })
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    await page.goto('/?tab=activity')
    const links = page.getByRole('link', { name: 'QA entity link', exact: true })
    await expect(links).toHaveCount(2)
    await expect(page.getByText('QA rejected link')).toHaveCount(0)
    await expect(links.first()).toHaveAttribute('href', '/?tab=entities')
    await expect(links.last()).toHaveAttribute('href', '/?tab=entities')
    await links.first().focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(/\?tab=entities$/)
    await expect(page.getByRole('tab', { name: 'Entities', exact: true })).toHaveAttribute('data-state', 'active')
    await page.goto('/?tab=activity')
    await links.last().click()
    await expect(page).toHaveURL(/\?tab=entities$/)
    await expect(page.getByRole('tab', { name: 'Entities', exact: true })).toHaveAttribute('data-state', 'active')
    expect(errors).toEqual([])
  })
}
