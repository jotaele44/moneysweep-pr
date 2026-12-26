import { expect, test } from "@playwright/test";

test("Top Entities tab is discoverable and wires ranking/history/signals APIs", async ({ page }) => {
  const categoriesResponse = page.waitForResponse(
    (response) => response.url().includes("/leaderboards/categories") && response.status() === 200,
  );
  const topResponse = page.waitForResponse(
    (response) => response.url().includes("/leaderboards/top") && response.status() === 200,
  );
  const historyResponse = page.waitForResponse(
    (response) => response.url().includes("/leaderboards/history") && response.status() === 200,
  );
  const signalsResponse = page.waitForResponse(
    (response) => response.url().includes("/leaderboards/signals") && response.status() === 200,
  );

  await page.goto("/", { waitUntil: "domcontentloaded" });
  await page.getByRole("tab", { name: "Top Entities" }).click();
  await expect(page).toHaveURL(/tab=leaderboards/);

  const categories = await (await categoriesResponse).json();
  expect(categories.rankingContractVersion).toBe("moneysweep.leaderboard/v1.1");
  expect(categories.categories).toEqual(expect.any(Array));
  expect(categories.categories.some((row) => row.id === "debt_issuance")).toBe(true);

  const ranking = await (await topResponse).json();
  expect(ranking).toMatchObject({
    categoryId: "contract_award",
    rankingVersion: "moneysweep.leaderboard/v1.1",
    tiesIncluded: true,
  });
  expect((await (await historyResponse).json()).snapshots).toEqual(expect.any(Array));
  expect((await (await signalsResponse).json()).certificationState).toBe("AUDIT_ONLY");
  await expect(page.getByRole("heading", { name: "Top financial entities" })).toBeVisible();
  await expect(page.getByText("Reconciliation")).toBeVisible();
  await expect(page.getByText("Frozen history / movers")).toBeVisible();
});

test("name-derived donor category fails closed instead of synthesizing identity", async ({ page }) => {
  await page.goto("/?tab=leaderboards", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Top financial entities" })).toBeVisible();

  const request = page.waitForRequest(
    (req) => req.url().includes("/leaderboards/top") && req.url().includes("category=campaign_donor_contribution"),
  );
  await page.getByLabel("Financial category").selectOption("campaign_donor_contribution");
  await request;

  await expect(page.getByText("No certifiable ranking rows for this category.", { exact: false })).toBeVisible();
  await expect(page.getByText("CANDIDATE_NOT_IDENTITY")).toBeVisible();
});

test("debt issuance remains a distinct financial measure", async ({ page }) => {
  const request = page.waitForResponse(
    (response) => response.url().includes("/leaderboards/top") && response.url().includes("category=debt_issuance") && response.status() === 200,
  );
  await page.goto("/?tab=leaderboards", { waitUntil: "domcontentloaded" });
  await page.getByLabel("Financial category").selectOption("debt_issuance");
  const body = await (await request).json();
  expect(body.metricType).toBe("DEBT_ISSUED_PAR");
  expect(body.rows.length).toBeGreaterThan(0);
});

// Exercise all six endpoints through the real dashboard and mounted API. This
// is a bounded read-only reconciliation of the committed canonical_v1 dataset;
// it is not certification of live acquisition or cross-domain geometry.
for (const width of [390, 1440]) {
  test(`leaderboard six-route reconciliation and entity handoff (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    const errors = []
    const mutations = []
    page.on('pageerror', (error) => errors.push(error.message))
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url())
      if (!['localhost', '127.0.0.1'].includes(url.hostname)) return route.abort()
      if (!['GET', 'OPTIONS'].includes(route.request().method())) {
        mutations.push(route.request().method())
        return route.abort()
      }
      return route.continue()
    })
    const wait = (path, category) => page.waitForResponse((response) => {
      const url = new URL(response.url())
      return url.pathname === path && (!category || url.searchParams.get('category') === category) && response.status() === 200
    })
    const pending = ['categories', 'top', 'history', 'movers', 'signals'].map((name) =>
      wait('/leaderboards/' + name, name === 'categories' ? null : 'contract_award'))
    await page.goto('/?tab=leaderboards', { waitUntil: 'domcontentloaded' })
    const [catalog, top, history, movers, signals] = await Promise.all(pending.map(async (response) => (await response).json()))
    expect(catalog.rankingContractVersion).toBe('moneysweep.leaderboard/v1.1')
    expect(top.accounting.arithmeticClosed).toBe(true)
    expect(history.snapshots).toEqual(expect.any(Array))
    expect(movers.rows).toEqual(expect.any(Array))
    expect(signals.certificationState).toBe('AUDIT_ONLY')

    const debtResponse = wait('/leaderboards/top', 'debt_issuance')
    await page.getByRole('combobox', { name: 'Financial category' }).selectOption('debt_issuance')
    const debt = await (await debtResponse).json()
    expect(debt.metricType).toBe('DEBT_ISSUED_PAR')
    expect(debt.rows.length).toBeGreaterThan(0)
    const inspect = page.getByRole('button', { name: 'Inspect', exact: true }).first()
    await expect(inspect).toBeVisible()
    const detailResponse = page.waitForResponse((response) =>
      new URL(response.url()).pathname.startsWith('/leaderboards/entity/') && response.status() === 200)
    await inspect.click()
    const detail = await (await detailResponse).json()
    expect(detail.entityId).toBe(debt.rows[0].entityId)
    expect(detail.identityState).toBe('CANONICAL_V1_ENTITY_ID')
    expect(detail.mapHandoff.state).toBe('REFERENCE_ONLY_NO_CERTIFIED_GEOMETRY')
    await expect(page.getByRole('heading', { name: 'Entity neighborhood' })).toBeVisible()
    expect(errors).toEqual([])
    expect(mutations).toEqual([])
  })
}
