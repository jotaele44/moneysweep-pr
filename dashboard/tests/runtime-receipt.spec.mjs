import fs from 'node:fs'
import { expect, test } from '@playwright/test'
import { expected, observed, testTitle, validateObservations, widths, project, compareReceipt } from './fixtures/runtime-receipt.mjs'

const pin = JSON.parse(fs.readFileSync(new URL('../../federation/spatial/pr_grid_geographic_v2.pin.json', import.meta.url), 'utf8'))
const CELL = 'PRG2:L1:R075:C0234'
const noGeometry = async (page) => {
  await expect(page.locator('canvas, .maplibregl-map, .mapboxgl-map, .cesium-widget, .leaflet-container')).toHaveCount(0)
}
for (const width of widths) {
  test(testTitle(width), async ({ page }, info) => {
    await page.setViewportSize({ width, height: 900 })
    const failures = [], mutations = []
    page.on('pageerror', () => failures.push('page error'))
    await page.route('**/*', async (route) => {
      const url = new URL(route.request().url())
      if (!['127.0.0.1', 'localhost'].includes(url.hostname)) return route.abort()
      if (!['GET', 'OPTIONS'].includes(route.request().method())) {
        mutations.push(route.request().method())
        return route.abort()
      }
      return route.continue()
    })
    const wait = (pathname, category) => page.waitForResponse((response) => {
      const url = new URL(response.url())
      return url.pathname === pathname && (!category || url.searchParams.get('category') === category) && response.status() === 200
    })
    const checks = (name) => observed(info, width, name)
    await page.goto('/')
    const pending = ['categories', 'top', 'history', 'movers', 'signals'].map((name) => wait('/leaderboards/' + name, name === 'categories' ? null : 'contract_award'))
    await page.getByRole('tab', { name: 'Top Entities' }).click()
    await expect(page).toHaveURL(/tab=leaderboards/)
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
    await expect(page.getByText(/Top .*DEBT_ISSUED_PAR/)).toBeVisible()
    await expect(page.getByRole('heading', {name: 'Reconciliation'})).toBeVisible()
    const detailResponse = page.waitForResponse((r) => new URL(r.url()).pathname.startsWith('/leaderboards/entity/') && r.status() === 200)
    await page.getByRole('button', { name: 'Inspect', exact: true }).first().click()
    const detail = await (await detailResponse).json()
    expect(detail.entityId === debt.rows[0].entityId).toBe(true)
    expect(detail.identityState).toBe('CANONICAL_V1_ENTITY_ID')
    expect(detail.mapHandoff.state).toBe('REFERENCE_ONLY_NO_CERTIFIED_GEOMETRY')
    expect(detail.mapHandoff.geometryAuthority).toContain('MoneySweep does not promote')
    expect(Object.keys(detail.mapHandoff).sort()).toEqual(['geometryAuthority','municipalities','municipalityIds','state'])
    await expect(page.getByRole('heading', { name: 'Entity neighborhood' })).toBeVisible()
    expect(await page.getByText(detail.entityId, { exact: true }).count()).toBeGreaterThan(1)
    await expect(page.getByText('Map handoff', { exact: true })).toBeVisible()
    await noGeometry(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await checks('data-leaderboard'); await checks('identity-entity'); await checks('geometry-leaderboard')
    const identityResponse = wait('/api/grid/v2/identity/L1')
    await page.getByRole('tab', { name: 'Grid Cells' }).click()
    const identity = await (await identityResponse).json()
    expect(identity.Grid_Identity).toMatchObject({
      Grid_ID: pin.grid_id, Grid_Version: pin.grid_version, Grid_Level: pin.default_level,
      CRS: pin.crs, Geometry_Authority: pin.geometry_authority, Authority_Commit: pin.authority_commit,
      Grid_Manifest_SHA256: pin.grid_manifest_sha256,
    })
    expect(identity.Geometry_Included).toBe(false)
    await expect(page.getByTestId('grid-identity-grid')).toHaveText(`${pin.grid_id} ${pin.grid_version}`)
    await expect(page.getByText('No (reference only)', { exact: true })).toBeVisible()
    const profileResponse = page.waitForResponse((r) => new URL(r.url()).pathname.startsWith('/api/grid/v2/profile/') && r.status() === 200)
    await page.getByLabel('Cell ID').fill(CELL)
    await page.getByRole('button', { name: 'Read profile' }).click()
    const profile = await (await profileResponse).json()
    expect(profile).toMatchObject({ Cell_ID: CELL, Data_State: 'NO_DATA', Profile_Storage_State: 'NOT_CONFIGURED', Geometry_Included: false, Record_Count: 0 })
    expect(profile.Grid_Identity).toEqual({ ...identity.Grid_Identity, Cell_ID: CELL })
    expect(profile.Grid_Deep_Link).toBe(identity.Handoff_Template.replace('<Cell_ID>', CELL))
    await expect(page.getByTestId('grid-profile-cell')).toHaveText(CELL)
    await expect(page.getByTestId('grid-profile-data-state')).toHaveText('NO_DATA')
    await expect(page.getByTestId('grid-profile-explanation')).toContainText('not a verified zero')
    await expect(page.getByTestId('grid-profile-deep-link')).toHaveText(profile.Grid_Deep_Link)
    await noGeometry(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    await checks('data-grid'); await checks('identity-cell'); await checks('geometry-grid'); await checks('device-home')
    await page.goto('/runtime-receipt-invalid-route')
    await expect(page.getByRole('heading', { name: 'Page Not Found' })).toBeVisible()
    await noGeometry(page)
    await checks('geometry-fallback')
    await page.getByRole('button', { name: 'Go Home' }).click()
    await expect(page).toHaveURL(/\/$/)
    await expect(page.getByRole('tab', { name: 'Grid Cells' })).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    expect(failures).toEqual([])
    expect(mutations).toEqual([])
    await checks('device-fallback')
  })
}

test('runtime receipt validator rejects incomplete, duplicate, wrong-device and nonpassing observations', () => {
  const sample = () => widths.map(width => ({ title: testTitle(width), status: 'passed', expectedStatus: 'passed', retry: 0, projectName: project, attachments: expected(width) }))
  const mutations = [
    r => r.pop(), r => r.push(r[0]), r => r[0].attachments.pop(),
    r => r[0].attachments[0].target = '/wrong', r => r[0].attachments[0].device = 'desktop',
    r => r[0].attachments[0].outcome = 'fail', r => r[0].attachments[1] = r[0].attachments[0],
    r => r[0].status = 'skipped', r => r[0].status = 'failed', r => r[0].retry = 1,
    r => r[0].expectedStatus = 'failed', r => r[0].projectName = 'wrong',
  ]
  expect(Object.values(validateObservations(sample())).flatMap(d => d.checks)).toHaveLength(18)
  for (const mutate of mutations) {
    const records = sample(); mutate(records)
    expect(() => validateObservations(records)).toThrow()
  }
  expect(() => compareReceipt({ dimensions: {} }, { dimensions: { data: {} } })).toThrow()
})
