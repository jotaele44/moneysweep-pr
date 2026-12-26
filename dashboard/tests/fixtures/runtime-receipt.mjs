// Closed observation denominator. The reporter accepts only actual, successful,
// non-retried tests and their exact named check attachments, never API payloads.
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { isDeepStrictEqual } from 'node:util'

const root = fileURLToPath(new URL('../../../', import.meta.url))
export const spec = 'dashboard/tests/runtime-receipt.spec.mjs'
export const receiptPath = '.federation/gui-runtime-receipt.json'
export const project = 'chromium-gui-parity'
const dimensions = { data: 'route_backend_data', identity: 'identity_round_trip', geometry: 'geometry_absent', device: 'device_route' }
const names = {
  'data-leaderboard': ['data', '/', 'Six real read endpoints; canonical accounting, distinct debt metric and visible reconciliation.'],
  'data-grid': ['data', '/', 'Real pinned grid and unconfigured profile; NO_DATA is not a verified zero.'],
  'identity-entity': ['identity', '/', 'Selected ranking identity equals the real returned detail and displayed ID.'],
  'identity-cell': ['identity', '/', 'Consumer pin and submitted cell agree with actual API, displayed identity and handoff.'],
  'geometry-leaderboard': ['geometry', '/', 'Reference-only municipality handoff; no certified geometry or spatial renderer.'],
  'geometry-grid': ['geometry', '/', 'Actual pin and profile exclude geometry; Spiderweb reference only.'],
  'device-home': ['device', '/', 'Root navigation, leaderboard and grid controls usable without horizontal document overflow.'],
  'device-fallback': ['device', '*', 'Unknown route shows 404 and Go Home returns to the dashboard.'],
  'geometry-fallback': ['geometry', '*', 'Unknown route renders no spatial geometry.'],
}
export const widths = [390, 1440]
export const testTitle = (width) => `canonical runtime observation (${width}px)`
export function expected(width) {
  if (!widths.includes(width)) throw new Error('Unexpected width')
  const device = width === 390 ? 'mobile_web' : 'desktop'
  return Object.entries(names).map(([name, [dimension, target, detail]]) => ({
    id: `${name}-${width}`, kind: dimensions[dimension], target, outcome: 'pass', device, detail,
  }))
}

export async function observed(testInfo, width, name) {
  const check = expected(width).find((item) => item.id === `${name}-${width}`)
  if (!check) throw new Error('Unexpected observation')
  await testInfo.attach('runtime-check', { contentType: 'application/json', body: JSON.stringify(check) })
}

export function validateObservations(records) {
  if (!Array.isArray(records) || records.length !== widths.length) throw new Error('Missing or duplicate runtime test')
  const result = { data: [], identity: [], geometry: [], device: [] }
  for (const width of widths) {
    const matches = records.filter((record) => record.title === testTitle(width))
    if (matches.length !== 1) throw new Error('Missing or duplicate device test')
    const { status, expectedStatus, retry, projectName, attachments } = matches[0]
    if (status !== 'passed' || expectedStatus !== 'passed' || retry !== 0 || projectName !== project) throw new Error('Runtime test did not pass on first attempt')
    const checks = expected(width)
    if (!Array.isArray(attachments) || attachments.length !== checks.length) throw new Error('Wrong observation denominator')
    for (const check of checks) {
      const matching = attachments.filter((item) => item.id === check.id)
      if (matching.length !== 1 || !isDeepStrictEqual(matching[0], check)) throw new Error('Invalid or duplicate observation')
      const dimension = Object.keys(dimensions).find((key) => dimensions[key] === check.kind)
      result[dimension].push(check)
    }
  }
  return Object.fromEntries(Object.entries(result).map(([key, checks]) => [key, { result: 'PASS', checks }]))
}

export const boundPaths = [
  spec, 'dashboard/tests/fixtures/runtime-receipt.mjs', 'dashboard/gui-parity.playwright.config.mjs',
  'dashboard/vite.config.js', 'dashboard/package.json', 'dashboard/package-lock.json',
  '.github/workflows/gui-capability-parity.yml', 'requirements.txt', 'server/backend/requirements.txt',
  'data', 'federation/spatial', 'registry/spatial', 'schemas', 'src', 'server/ingestion',
]
export const compareReceipt = (previous, current) => {
  for (const key of ['schema_version', 'repository', 'generator', 'bound_paths', 'dimensions']) {
    if (!isDeepStrictEqual(previous[key], current[key])) throw new Error(`Committed runtime receipt differs: ${key}`)
  }
}

export default class RuntimeReporter {
  records = []
  onTestEnd(test, result) {
    if (path.resolve(test.location.file) !== path.join(root, spec)) return
    if (!widths.some((width) => test.title === testTitle(width))) return
    this.records.push({
      title: test.title, status: result.status, expectedStatus: test.expectedStatus,
      retry: result.retry, projectName: test.parent.project()?.name,
      attachments: result.attachments.filter((item) => item.name === 'runtime-check').map((item) => {
        if (item.contentType !== 'application/json' || !item.body) throw new Error('Invalid runtime attachment')
        return JSON.parse(item.body.toString('utf8'))
      }),
    })
  }
  async onEnd(result) {
    if (result.status !== 'passed') return
    try {
      const dimensions = validateObservations(this.records)
      const subject = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim()
      const ci = process.env.GITHUB_ACTIONS === 'true'
      if (ci && (process.env.GITHUB_SHA !== subject || process.env.GITHUB_REPOSITORY?.toLowerCase() !== 'jotaele44/moneysweep-pr' || !/^\d+$/.test(process.env.GITHUB_RUN_ID ?? ''))) throw new Error('CI receipt subject or run is not bound to checkout')
      const contract = JSON.parse(fs.readFileSync(path.join(root, '.federation/gui_backend_contract.json'), 'utf8'))
      const committed = path.join(root, receiptPath)
      if (!fs.existsSync(committed) && Object.values(contract.runtime_evidence).some((entry) => entry.state === 'PASS')) throw new Error('Contract claims PASS without committed runtime receipt')
      const receipt = {
        schema_version: 'federation.gui-runtime-receipt/1.0',
        repository: 'jotaele44/moneysweep-pr',
        subject_commit: subject,
        generated_at: new Date().toISOString(),
        generator: { tool: 'playwright', version: JSON.parse(fs.readFileSync(path.join(root, 'dashboard/node_modules/@playwright/test/package.json'), 'utf8')).version, spec, projects: [project] },
        run: ci ? { kind: 'ci', url: `https://github.com/${process.env.GITHUB_REPOSITORY}/actions/runs/${process.env.GITHUB_RUN_ID}` } : { kind: 'local' },
        bound_paths: boundPaths,
        dimensions,
      }
      if (fs.existsSync(committed)) {
        compareReceipt(JSON.parse(fs.readFileSync(committed, 'utf8')), receipt)
        console.log('runtime receipt: matches committed receipt (18 checks; data PASS, identity PASS, geometry PASS, device PASS)')
      } else {
        console.log('runtime receipt: bootstrap only (18 checks; data PASS, identity PASS, geometry PASS, device PASS)')
      }
      const output = path.join(root, 'dashboard/test-results')
      fs.mkdirSync(output, { recursive: true })
      fs.writeFileSync(path.join(output, 'canonical-runtime-receipt.json'), JSON.stringify(receipt, null, 2) + '\n')
      fs.writeFileSync(path.join(output, 'canonical-runtime-observations.json'), JSON.stringify(this.records, null, 2) + '\n')
    } catch (error) {
      console.error('Runtime receipt rejected:', error.message)
      return { status: 'failed' }
    }
  }
}
