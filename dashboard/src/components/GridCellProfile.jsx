import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableHeader, TableBody, TableRow, TableCell } from '@/components/ui/table'
import { GRID_LEVELS, validateCellId } from '@/lib/gridCellId'
import { useGridV2CellProfile, useGridV2Identity } from '@/lib/hooks'
import { scrollRegion } from '@/lib/scrollRegion'

// default_level in federation/spatial/pr_grid_geographic_v2.pin.json
const DEFAULT_LEVEL = 'L1'

// Fields every profile carries; anything else in a row is domain-owned and is
// listed as returned rather than interpreted.
const CORE_FIELDS = new Set([
  'Grid_Identity', 'Repository', 'Cell_ID', 'Data_State', 'Coverage_State', 'Record_Count',
  'Geometry_Included', 'Profile_Storage_State', 'Grid_Deep_Link',
])

const STORAGE_EXPLANATION = {
  NOT_CONFIGURED: 'No profile root is configured on this backend (PRII_GRID_V2_PROFILE_ROOT).',
  CONFIGURED_MISSING_ARTIFACT: 'A profile root is configured, but the artifact or its receipt for this level is missing.',
  CONFIGURED: 'Read from the receipt-verified profile artifact for this level.',
}

const DATA_STATE_EXPLANATION = {
  NO_DATA: 'NO_DATA: no verified profile covers this cell. This is not a verified zero.',
  ZERO_RECORDS: 'ZERO_RECORDS: verified coverage, and no records in this cell.',
  HAS_RECORDS: 'HAS_RECORDS: the verified profile lists records in this cell.',
}

function Metric({ label, value, testId }) {
  return (
    <div className="rounded-md border border-border bg-card/70 px-3 py-2">
      <div className="text-[10px] uppercase tracking-wide text-muted-foreground">{label}</div>
      <div data-testid={testId} className="mt-1 break-all font-mono text-sm font-semibold text-foreground">{value}</div>
    </div>
  )
}

function shortHash(value) {
  return typeof value === 'string' && value.length > 12 ? `${value.slice(0, 12)}…` : (value ?? '—')
}

function fieldValue(value) {
  if (value == null) return '—'
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}

function FailClosed({ title, error, onRetry, testId }) {
  return (
    <div role="alert" data-testid={testId} className="rounded-md border border-destructive/60 bg-destructive/10 p-3 text-xs">
      <div className="font-semibold text-foreground">{title}</div>
      <div className="mt-1 break-all font-mono text-[11px] text-muted-foreground">{error?.message || 'The request failed.'}</div>
      <Button type="button" variant="secondary" className="mt-2 min-h-11" onClick={onRetry}>Retry</Button>
    </div>
  )
}

function IdentityPanel({ level, query }) {
  const identity = query.data?.Grid_Identity
  return (
    <section aria-label="Pinned grid identity" className="border-b border-border p-3">
      <div className="mb-2 text-xs font-semibold text-foreground">Pinned grid identity · {level}</div>
      {query.isError ? (
        <FailClosed title="Grid pin unavailable (fail-closed)" error={query.error} onRetry={() => query.refetch()} testId="grid-identity-error" />
      ) : !identity ? (
        <div role="status" className="text-xs text-muted-foreground">Reading the grid pin…</div>
      ) : (
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          <Metric label="Grid" value={`${identity.Grid_ID ?? '—'} ${identity.Grid_Version ?? ''}`} testId="grid-identity-grid" />
          <Metric label="CRS" value={identity.CRS ?? '—'} />
          <Metric label="Geometry authority" value={identity.Geometry_Authority ?? '—'} />
          <Metric label="Authority commit" value={shortHash(identity.Authority_Commit)} />
          <Metric label="Grid manifest SHA-256" value={shortHash(identity.Grid_Manifest_SHA256)} />
          <Metric label="Repository" value={query.data?.Repository ?? '—'} />
          <Metric label="Geometry included" value={query.data?.Geometry_Included === false ? 'No (reference only)' : '—'} />
          <Metric label="Hand-off template" value={query.data?.Handoff_Template ?? '—'} />
        </div>
      )}
    </section>
  )
}

function ProfilePanel({ request, query }) {
  if (!request) {
    return (
      <p className="p-3 text-xs text-muted-foreground" data-testid="grid-profile-prompt">
        Enter a Cell_ID to read this repository&apos;s profile for that cell. Geometry stays with Spiderweb: this view never draws or generates cells.
      </p>
    )
  }
  if (query.isError) {
    return (
      <div className="p-3">
        <FailClosed title={`Profile for ${request.cellId} unavailable (fail-closed)`} error={query.error} onRetry={() => query.refetch()} testId="grid-profile-error" />
      </div>
    )
  }
  const profile = query.data
  if (!profile) {
    return <div role="status" className="p-3 text-xs text-muted-foreground">Reading the profile for {request.cellId}…</div>
  }

  const extra = Object.entries(profile).filter(([key]) => !CORE_FIELDS.has(key))
  const checkedAt = query.dataUpdatedAt ? new Date(query.dataUpdatedAt).toLocaleString() : '—'
  return (
    <section aria-label="Cell profile" className="flex min-h-0 flex-1 flex-col">
      <div className="grid grid-cols-2 gap-2 border-b border-border p-3 md:grid-cols-5">
        <Metric label="Cell" value={profile.Cell_ID ?? request.cellId} testId="grid-profile-cell" />
        <Metric label="Data state" value={profile.Data_State ?? '—'} testId="grid-profile-data-state" />
        <Metric label="Records" value={profile.Record_Count ?? '—'} testId="grid-profile-record-count" />
        <Metric label="Coverage" value={profile.Coverage_State ?? '—'} testId="grid-profile-coverage" />
        <Metric label="Storage" value={profile.Profile_Storage_State ?? '—'} testId="grid-profile-storage" />
      </div>
      <div className="space-y-1 border-b border-border p-3 text-xs text-muted-foreground">
        <p data-testid="grid-profile-explanation">{DATA_STATE_EXPLANATION[profile.Data_State] ?? `Unrecognised data state ${profile.Data_State}.`}</p>
        <p>{STORAGE_EXPLANATION[profile.Profile_Storage_State] ?? ''}</p>
        <p>
          Checked {checkedAt}. The profile artifact carries no materialization timestamp, so this is when the view read it, not when the profile was built.
        </p>
        {profile.Grid_Deep_Link && (
          <p>Spiderweb hand-off path: <code className="break-all font-mono text-foreground" data-testid="grid-profile-deep-link">{profile.Grid_Deep_Link}</code></p>
        )}
      </div>
      {extra.length > 0 && (
        <div {...scrollRegion('Cell profile fields')} className="ms-scroll-region min-h-0 flex-1 overflow-auto">
          <Table>
            <TableHeader className="sticky top-0 bg-card">
              <TableRow className="border-border hover:bg-transparent">
                <TableCell className="text-xs font-semibold">Domain field</TableCell>
                <TableCell className="text-xs font-semibold">Value as returned</TableCell>
              </TableRow>
            </TableHeader>
            <TableBody>
              {extra.map(([key, value]) => (
                <TableRow key={key} className="border-border">
                  <TableCell className="whitespace-nowrap font-mono text-xs">{key}</TableCell>
                  <TableCell className="max-w-[520px] break-all font-mono text-xs text-muted-foreground">{fieldValue(value)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  )
}

export default function GridCellProfile() {
  const [level, setLevel] = useState(DEFAULT_LEVEL)
  const [draft, setDraft] = useState('')
  const [validationError, setValidationError] = useState(null)
  const [request, setRequest] = useState(null)
  const identityQuery = useGridV2Identity(level)
  const profileQuery = useGridV2CellProfile(request?.level, request?.cellId)

  const submit = (event) => {
    event.preventDefault()
    const cellId = draft.trim()
    const problem = validateCellId(cellId, level)
    setValidationError(problem)
    if (problem) return
    // The same cell keeps the same query key, which would not refetch; a
    // profile can be materialised or replaced after the first lookup.
    if (request?.level === level && request?.cellId === cellId) {
      profileQuery.refetch()
      return
    }
    setRequest({ level, cellId })
  }

  return (
    <div className="flex h-full flex-col overflow-y-auto">
      <form onSubmit={submit} noValidate className="ms-filter-bar flex flex-wrap items-center gap-2 border-b border-border p-2">
        <span className="text-xs font-medium text-foreground">PR Grid V2 cell profile</span>
        <select
          value={level}
          onChange={(event) => setLevel(event.target.value)}
          aria-label="Grid level"
          className="ms-filter-control h-7 rounded-md border border-input bg-background px-2 text-xs"
        >
          {GRID_LEVELS.map((value) => <option key={value} value={value}>{value}</option>)}
        </select>
        <Input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          aria-label="Cell ID"
          aria-invalid={validationError ? 'true' : 'false'}
          aria-describedby={validationError ? 'grid-cell-validation' : undefined}
          placeholder="PRG2:L1:R075:C0234"
          spellCheck={false}
          autoComplete="off"
          className="ms-filter-control h-7 w-full max-w-[260px] font-mono text-xs"
        />
        <Button type="submit" size="sm" className="min-h-11">Read profile</Button>
        {validationError && (
          <p id="grid-cell-validation" role="alert" data-testid="grid-cell-validation" className="basis-full text-xs text-destructive">
            {validationError}
          </p>
        )}
      </form>
      <IdentityPanel level={level} query={identityQuery} />
      <ProfilePanel request={request} query={profileQuery} />
    </div>
  )
}
