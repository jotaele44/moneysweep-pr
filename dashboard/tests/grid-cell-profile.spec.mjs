import { expect, test } from "@playwright/test";

// The backend runs with PRII_GRID_V2_PROFILE_ROOT empty (gui-parity config), so
// the first test exercises the real pin and the real NOT_CONFIGURED boundary.
// The third routes the profile endpoint to show how the view renders a
// fail-closed 503 and a verified profile; those responses are browser-only
// fixtures shaped like server/backend/grid_v2_api.py's, never committed data.
const CELL = "PRG2:L1:R075:C0234";
const PROFILE_PATH = "/api/grid/v2/profile/";

function runtimeFailures(page) {
  const failures = [];
  page.on("pageerror", (error) => failures.push(`page error: ${error.message}`));
  return failures;
}

async function openGridCells(page) {
  const identity = page.waitForResponse(
    (response) => response.url().includes("/api/grid/v2/identity/L1") && response.status() === 200,
  );
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await page.getByRole("tab", { name: "Grid Cells" }).click();
  await expect(page).toHaveURL(/tab=grid-cells/);
  return (await identity).json();
}

test("Grid Cells reads the real pin and reports an unconfigured cell as NO_DATA, not zero", async ({ page }) => {
  const failures = runtimeFailures(page);
  const identity = await openGridCells(page);
  expect(identity.Grid_Identity).toMatchObject({ Grid_ID: "PR_GRID_GEOGRAPHIC_V2", Grid_Level: "L1" });
  expect(identity.Geometry_Included).toBe(false);
  await expect(page.getByTestId("grid-identity-grid")).toHaveText(
    `${identity.Grid_Identity.Grid_ID} ${identity.Grid_Identity.Grid_Version}`,
  );
  await expect(page.getByTestId("grid-profile-prompt")).toBeVisible();

  const profileResponse = page.waitForResponse((response) => response.url().includes(PROFILE_PATH));
  await page.getByLabel("Cell ID").fill(CELL);
  await page.getByRole("button", { name: "Read profile" }).click();
  const response = await profileResponse;
  expect(response.status()).toBe(200);
  const profile = await response.json();
  expect(profile).toMatchObject({ Cell_ID: CELL, Data_State: "NO_DATA", Profile_Storage_State: "NOT_CONFIGURED" });

  await expect(page.getByTestId("grid-profile-data-state")).toHaveText("NO_DATA");
  await expect(page.getByTestId("grid-profile-record-count")).toHaveText("0");
  await expect(page.getByTestId("grid-profile-storage")).toHaveText("NOT_CONFIGURED");
  await expect(page.getByTestId("grid-profile-explanation")).toContainText("not a verified zero");
  await expect(page.getByTestId("grid-profile-deep-link")).toHaveText(profile.Grid_Deep_Link);
  expect(failures, failures.join("\n")).toEqual([]);
});

test("malformed, out-of-range and wrong-level Cell_IDs are refused before any request", async ({ page }) => {
  const profileRequests = [];
  page.on("request", (request) => {
    if (request.url().includes(PROFILE_PATH)) profileRequests.push(request.url());
  });
  await openGridCells(page);
  const input = page.getByLabel("Cell ID");
  const submit = page.getByRole("button", { name: "Read profile" });

  await submit.click();
  await expect(page.getByTestId("grid-cell-validation")).toContainText("Enter a Cell_ID");

  await input.fill("PRG2:L1:R75:C0234");
  await submit.click();
  await expect(page.getByTestId("grid-cell-validation")).toContainText("Malformed V2 Cell_ID");

  await input.fill("PRG2:L1:R134:C0000");
  await submit.click();
  await expect(page.getByTestId("grid-cell-validation")).toContainText("out of range for L1");

  await input.fill("PRG2:L2:R010:C0010");
  await submit.click();
  await expect(page.getByTestId("grid-cell-validation")).toContainText("does not match the selected level L1");
  await expect(input).toHaveAttribute("aria-invalid", "true");

  expect(profileRequests).toEqual([]);
});

for (const width of [390, 1440]) {
  test(`a fail-closed 503 shows its detail, and Retry and resubmitting read the profile again (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const failures = runtimeFailures(page);
    let calls = 0;
    await page.route(`**${PROFILE_PATH}**`, async (route) => {
      calls += 1;
      if (calls === 1) {
        await route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ detail: "profile validation BLOCKED: profile Output_SHA256 mismatch" }),
        });
        return;
      }
      // The profile is re-materialised between the second and third reads.
      const count = calls === 2 ? 4 : 5;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          Grid_Identity: { Grid_ID: "PR_GRID_GEOGRAPHIC_V2", Grid_Version: "2.0.0-rc1", Grid_Level: "L1", Cell_ID: CELL },
          Repository: "moneysweep-pr",
          Cell_ID: CELL,
          Data_State: "HAS_RECORDS",
          Coverage_State: "VERIFIED",
          Record_Count: count,
          Geometry_Included: false,
          Grid_Deep_Link: `/grid/PR_GRID_GEOGRAPHIC_V2/2.0.0-rc1/L1/${CELL}`,
          Profile_Storage_State: "CONFIGURED",
          Contract_Count: count,
        }),
      });
    });

    await openGridCells(page);
    await page.getByLabel("Cell ID").fill(CELL);
    await page.getByRole("button", { name: "Read profile" }).click();

    const alert = page.getByTestId("grid-profile-error");
    await expect(alert).toContainText("unavailable (fail-closed)");
    await expect(alert).toContainText("HTTP 503: profile validation BLOCKED: profile Output_SHA256 mismatch");
    const box = await alert.boundingBox();
    expect(box.x + box.width).toBeLessThanOrEqual(width + 1);

    await alert.getByRole("button", { name: "Retry" }).click();
    await expect(page.getByTestId("grid-profile-data-state")).toHaveText("HAS_RECORDS");
    await expect(page.getByTestId("grid-profile-record-count")).toHaveText("4");
    await expect(page.getByTestId("grid-profile-coverage")).toHaveText("VERIFIED");
    await expect(page.getByRole("cell", { name: "Contract_Count" })).toBeVisible();
    await expect(page.getByTestId("grid-profile-error")).toHaveCount(0);
    expect(calls).toBe(2);

    // Resubmitting the cell already shown must read it again, not reuse the cached profile.
    await page.getByRole("button", { name: "Read profile" }).click();
    await expect(page.getByTestId("grid-profile-record-count")).toHaveText("5");
    expect(calls).toBe(3);
    expect(failures, failures.join("\n")).toEqual([]);
  });
}

for (const width of [390, 1440]) {
  test(`explicit Retry replays the same read with real backend recovery (${width}px)`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    // Inject a deterministic transport failure, then let Retry call the real
    // read-only API. Never substitute a fabricated valid Cell_Profile.
    let calls = 0
    const paths = []
    const methods = []
    await page.route(`**${PROFILE_PATH}**`, async (route) => {
      calls++
      paths.push(new URL(route.request().url()).pathname)
      methods.push(route.request().method())
      if (calls === 1) return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled QA failure' }) })
      return route.continue()
    })
    await openGridCells(page)
    await page.getByLabel('Cell ID').fill(CELL)
    await page.getByRole('button', { name: 'Read profile' }).click()
    const retry = page.getByTestId('grid-profile-error').getByRole('button', { name: 'Retry' })
    await expect(retry).toBeVisible()
    const response = page.waitForResponse((r) => new URL(r.url()).pathname.startsWith(PROFILE_PATH) && r.status() === 200)
    await retry.focus()
    await page.keyboard.press('Enter')
    const body = await (await response).json()
    expect(body).toMatchObject({ Cell_ID: CELL, Data_State: 'NO_DATA', Profile_Storage_State: 'NOT_CONFIGURED' })
    await expect(page.getByTestId('grid-profile-explanation')).toContainText('not a verified zero')
    await expect(page.getByTestId('grid-profile-error')).toHaveCount(0)
    expect(calls).toBe(2)
    expect(paths[0]).toBe(paths[1])
    expect(methods).toEqual(['GET', 'GET'])
  })
}

test('identity Retry replays the same pinned identity read after controlled failure', async ({ page }) => {
  let calls = 0
  const paths = []
  const methods = []
  await page.route('**/api/grid/v2/identity/L1', async (route) => {
    calls++
    paths.push(new URL(route.request().url()).pathname)
    methods.push(route.request().method())
    // The shared query client retries once automatically, then shows a manual Retry.
    if (calls <= 2) return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled identity QA failure' }) })
    return route.continue()
  })
  await page.goto('/?tab=grid-cells')
  const retry = page.getByTestId('grid-identity-error').getByRole('button', { name: 'Retry' })
  await expect(retry).toBeVisible()
  expect(calls).toBe(2)
  const response = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/grid/v2/identity/L1' && r.status() === 200)
  await retry.click()
  const identity = await (await response).json()
  expect(identity.Grid_Identity).toMatchObject({ Grid_ID: 'PR_GRID_GEOGRAPHIC_V2', Grid_Level: 'L1' })
  expect(identity.Geometry_Included).toBe(false)
  await expect(page.getByTestId('grid-identity-error')).toHaveCount(0)
  await expect(page.getByTestId('grid-identity-grid')).toBeVisible()
  expect(calls).toBe(3)
  expect(new Set(paths).size).toBe(1)
  expect(methods).toEqual(['GET', 'GET', 'GET'])
})
