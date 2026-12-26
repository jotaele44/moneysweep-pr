import { expect, test } from "@playwright/test";

// The authoritative SEC data snapshot is intentionally not committed to the
// repository. CI therefore exercises the real terminal-free promotion boundary:
// the status endpoint is reachable, provider equivalence remains OPEN, the BPOP
// surface is discoverable, and absence of the independently certified artifacts
// fails closed rather than substituting fixture/provider data.
test("Ownership tab reaches the real certified-scope backend boundary", async ({ page }) => {
  const statusResponse = page.waitForResponse(
    (response) => response.url().includes("/deep-dive/ownership/status") && response.status() === 200,
  );
  const bpopResponse = page.waitForResponse(
    (response) => response.url().includes("/deep-dive/ownership/BPOP"),
  );

  await page.goto("/", { waitUntil: "domcontentloaded" });
  await page.getByRole("tab", { name: "Ownership" }).click();
  await expect(page).toHaveURL(/tab=ownership/);

  const status = await (await statusResponse).json();
  expect(status).toMatchObject({
    certifiedIssuer: "BPOP",
    providerEquivalence: "OPEN",
  });

  const bpop = await bpopResponse;
  expect([200, 503]).toContain(bpop.status());
  await expect(page.getByText(/Provider equivalence:/)).toContainText("OPEN");
  await expect(page.getByLabel("Ownership issuer")).toHaveValue("BPOP");

  if (bpop.status() === 503) {
    const expectedTitle = status.certificationState === "NOT_MOUNTED" ? "Ownership dataset not mounted" : status.available === false ? "Ownership dataset unresolved" : "Ownership data unavailable";
    await expect(page.getByText(expectedTitle, { exact: true })).toBeVisible();
  } else {
    await expect(page.getByText("Certification scope")).toBeVisible();
  }
});

test("OFG and EVTC are discoverable only as disabled regression controls", async ({ page }) => {
  await page.goto("/?tab=ownership", { waitUntil: "domcontentloaded" });
  const selector = page.getByLabel("Ownership issuer");
  await expect(selector.locator('option[value="OFG"]')).toBeDisabled();
  await expect(selector.locator('option[value="EVTC"]')).toBeDisabled();
  await expect(selector.locator('option[value="BPOP"]')).toBeEnabled();
});

for (const width of [390, 1440]) {
  test(`ownership copy reflects the actual unmounted scope (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    const statusResponse = page.waitForResponse((response) => new URL(response.url()).pathname === '/deep-dive/ownership/status' && response.status() === 200)
    await page.goto('/?tab=ownership', { waitUntil: 'domcontentloaded' })
    const status = await (await statusResponse).json()
    await expect(page.locator('header')).not.toContainText('certified ownership')
    await expect(page.getByLabel('Ownership issuer').locator('option[value="BPOP"]')).toHaveText('BPOP — Popular, Inc.')
    if (!status.available) {
      await expect(page.getByTestId('ownership-dataset-state')).toHaveText(status.certificationState === 'NOT_MOUNTED' ? 'Not mounted' : 'Unresolved')
      const statusRetry = page.waitForResponse((response) => new URL(response.url()).pathname === '/deep-dive/ownership/status' && response.status() === 200)
      const detailRetry = page.waitForResponse((response) => new URL(response.url()).pathname === '/deep-dive/ownership/BPOP')
      await page.getByRole('button', { name: 'Retry', exact: true }).click()
      expect((await (await statusRetry).json()).available).toBe(false)
      expect((await detailRetry).status()).toBe(503)
    }
    await expect(page.getByText(/Provider equivalence:/)).toContainText('OPEN')
  })
}
