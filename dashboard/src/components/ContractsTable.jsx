import { useMemo, useRef, useState } from 'react'
import { useContracts } from '@/lib/hooks'
import {
  Table, TableHeader, TableBody, TableRow, TableCell,
} from '@/components/ui/table'
import { Input } from '@/components/ui/input'
import {
  Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription,
} from '@/components/ui/sheet'
import QueryBoundary from '@/components/QueryBoundary'
import DetailRow from '@/components/DetailRow'
import SortHead from '@/components/SortHead'
import { FederationStatusBadge } from '@pr-federation/react'
import { fmtMoney, statusRole } from '@/lib/cs-format'
import { useSortable } from '@/lib/use-sortable'
import { scrollRegion } from '@/lib/scrollRegion'

function StatusBadge({ status, className }) {
  return (
    <FederationStatusBadge status={statusRole(status)} className={className}>
      {status}
    </FederationStatusBadge>
  )
}

export default function ContractsTable() {
  const query = useContracts()
  const contracts = query.data ?? []
  const [agency, setAgency] = useState('')
  const [open, setOpen] = useState(null)
  const detailOpener = useRef(null)
  const agencyInput = useRef(null)
  const normalizedAgency = agency.trim().toLowerCase()

  function openContract(contract, event) {
    detailOpener.current = event.currentTarget
    setOpen(contract)
  }

  function restoreContractFocus(event) {
    event.preventDefault()
    const opener = detailOpener.current
    detailOpener.current = null
    const target = opener?.isConnected ? opener : agencyInput.current
    target?.focus({ preventScroll: true })
  }

  const filtered = useMemo(
    () => (normalizedAgency
      ? contracts.filter((c) => (c.awardingName || '').toLowerCase().includes(normalizedAgency))
      : contracts),
    [contracts, normalizedAgency],
  )
  const { sorted: rows, sort, key, dir } = useSortable(filtered)
  const sorter = { sort, key, dir }
  const hasAgencyFilter = normalizedAgency.length > 0

  return (
    <div className="flex h-full flex-col">
      <div className="ms-filter-bar flex items-center justify-between gap-2 p-2">
        <span className="text-xs text-muted-foreground">{rows.length} contracts</span>
        <Input
          ref={agencyInput}
          value={agency}
          onChange={(e) => setAgency(e.target.value)}
          placeholder="Filter by awarding agency…"
          aria-label="Filter contracts by awarding agency"
          className="ms-filter-control h-7 w-[240px] bg-background text-xs"
        />
      </div>
      <div {...scrollRegion('Contracts table')} className="ms-scroll-region min-h-0 flex-1 overflow-auto">
        <QueryBoundary
          query={query}
          isEmpty={(d) => !d?.length}
          isFilteredEmpty={() => hasAgencyFilter && contracts.length > 0 && rows.length === 0}
          emptyLabel="No contracts"
          filteredEmptyLabel="No contracts match this agency"
          onResetFilters={() => setAgency('')}
        >
          <Table>
            <TableHeader className="sticky top-0 bg-card">
              <TableRow className="border-border hover:bg-transparent">
                <SortHead sortKey="contractNumber" sorter={sorter}>Contract</SortHead>
                <SortHead sortKey="awardingName" sorter={sorter}>Awarding</SortHead>
                <SortHead sortKey="contractorName" sorter={sorter}>Contractor</SortHead>
                <SortHead sortKey="municipality" sorter={sorter}>Municipio</SortHead>
                <SortHead sortKey="awardAmount" sorter={sorter} align="right" className="text-right">Amount</SortHead>
                <SortHead sortKey="status" sorter={sorter}>Status</SortHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((c) => (
                <TableRow
                  key={c.contractId}
                  role="button"
                  tabIndex={0}
                  onClick={(e) => openContract(c, e)}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openContract(c, e) } }}
                  className="cursor-pointer border-border hover:bg-muted/50 focus:bg-muted/50 focus:outline-hidden"
                >
                  <TableCell className="max-w-[160px] truncate text-xs text-foreground">{c.contractNumber || c.contractId}</TableCell>
                  <TableCell className="max-w-[160px] truncate text-xs text-foreground/80">{c.awardingName || '—'}</TableCell>
                  <TableCell className="max-w-[160px] truncate text-xs text-foreground/80">{c.contractorName || '—'}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{c.municipality || '—'}</TableCell>
                  <TableCell className="text-right font-mono text-xs tabular-nums text-foreground">{fmtMoney(c.awardAmount)}</TableCell>
                  <TableCell><StatusBadge status={c.status} className="text-[10px]" /></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </QueryBoundary>
      </div>

      <Sheet open={!!open} onOpenChange={(o) => !o && setOpen(null)}>
        <SheetContent onCloseAutoFocus={restoreContractFocus} className="w-full overflow-y-auto border-border bg-background text-foreground sm:max-w-md">
          {open && (
            <>
              <SheetHeader>
                <StatusBadge status={open.status} className="w-fit text-[10px]" />
                <SheetTitle className="text-left text-foreground">{open.serviceType || open.contractNumber}</SheetTitle>
                <SheetDescription className="text-left text-muted-foreground">{open.contractNumber} · {open.contractId}</SheetDescription>
              </SheetHeader>
              <dl className="mt-4 space-y-2 text-sm">
                <DetailRow k="Awarding entity" v={open.awardingName} />
                <DetailRow k="Contractor" v={open.contractorName} />
                <DetailRow k="Municipality" v={open.municipality} />
                <DetailRow k="Award amount" v={fmtMoney(open.awardAmount)} />
                <DetailRow k="Period" v={`${open.startDate || '?'} → ${open.endDate || '?'}`} />
                <DetailRow k="Fiscal year" v={open.fiscalYear} />
                <DetailRow k="Confidence" v={open.confidence} />
              </dl>
            </>
          )}
        </SheetContent>
      </Sheet>
    </div>
  )
}
