import styles from '../zip-design/Overview.module.css'
import { useSearchParams } from 'react-router-dom'
import { PanelLeft } from 'lucide-react'
import GlassSidebar from '@/components/GlassSidebar'
import { useGlassSidebar } from '@/lib/useGlassSidebar'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import StatsBar from '@/components/StatsBar'
import ContractsTable from '@/components/ContractsTable'
import EntitiesTable from '@/components/EntitiesTable'
import FinancialLeaderboards from '@/components/FinancialLeaderboards'
import RelationshipGraph from '@/components/RelationshipGraph'
import MunicipalityAggregates from '@/components/MunicipalityAggregates'
import CampaignFinance from '@/components/CampaignFinance'
import GovernmentChanges from '@/components/GovernmentChanges'
import DataSources from '@/components/DataSources'
import ApiKeysPanel from '@/components/ApiKeysPanel'
import OwnershipDeepDive from '@/components/OwnershipDeepDive'
import GridCellProfile from '@/components/GridCellProfile'
import ProgramTimeline from '@/components/ProgramTimeline'
import brandMark from "@/assets/icon-64.png?inline";
import { scrollRegion } from '@/lib/scrollRegion'

const PROGRAM_TIMELINE = [
  { id:'money-ingest', phase:'NOW', title:'Public-money source intake', detail:'Freeze and ingest contract, award, vendor, payment, and entity source manifestations.', category:'Acquisition' },
  { id:'money-entity', phase:'NEXT', title:'Entity identity resolution', detail:'Bind vendors and recipients using stable IDs and authoritative evidence rather than normalized names alone.', category:'Identity' },
  { id:'money-contracts', phase:'NEXT', title:'Contract and payment reconciliation', detail:'Close amounts, dates, amendments, and cardinality without synthesizing records through aggregation.', category:'Contracts' },
  { id:'money-rel', phase:'QUEUED', title:'Relationship analysis', detail:'Explore bounded relationships only after source and entity identity gates pass.', category:'Analysis' },
  { id:'money-receipt', phase:'BLOCKED', title:'Federation handoff receipts', detail:'Production acknowledgement and final LOCKSTEP receipts wait on upstream producer freshness and credentials.', category:'Federation' },
]

// API Keys writes to a local backend .env file, and Grid Cells queries the
// backend per cell — no backend exists in the OFFLINE/standalone export, so
// both tabs are hidden entirely there.
const OFFLINE = import.meta.env.VITE_OFFLINE === '1'

const TABS = [
  'activity', 'contracts', 'leaderboards', 'entities', 'government-changes', 'graph', 'municipios', 'campaign-finance',
  ...(OFFLINE ? [] : ['data-sources', 'api-keys']),
  'ownership',
  ...(OFFLINE ? [] : ['grid-cells']),
]

export default function Dashboard() {
  const [params, setParams] = useSearchParams()
  const tab = TABS.includes(params.get('tab')) ? params.get('tab') : 'contracts'
  const setTab = (value) => setParams((prev) => {
    prev.set('tab', value)
    return prev
  }, { replace: true })

  const sidebar = useGlassSidebar()

  // Behind the full-screen mobile overlay nothing may take focus.
  const covered = sidebar.mobile && sidebar.open

  const triggerClass = 'min-h-11 text-xs data-[state=active]:glow-border'

  return (
    <div
      className={`zip-surface zip-money zip-money-pushed ${styles.appShell}`}
      data-sidebar={sidebar.open ? 'open' : 'closed'}
      data-instant={sidebar.instant ? 'true' : undefined}
    >
      <GlassSidebar sidebar={sidebar} id="app-sidebar" tab={tab} onSelect={setTab} />
      <header className={styles.header} inert={covered}>
        <button
          type="button"
          ref={sidebar.toggleRef}
          onClick={sidebar.toggle}
          aria-label={sidebar.open ? 'Close navigation' : 'Open navigation'}
          aria-expanded={sidebar.open}
          aria-controls="app-sidebar"
          aria-keyshortcuts="Control+Backslash Meta+Backslash"
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary text-foreground"
        >
          <PanelLeft className="h-4 w-4" aria-hidden="true" />
        </button>
        <img src={brandMark} alt="" aria-hidden="true" className="h-6 w-6 rounded-md" />
        <div className={styles.brandCopy}>
          <h1 className="text-sm font-semibold leading-none text-foreground">MoneySweep PR</h1>
          <p className="mt-0.5 text-[11px] text-muted-foreground">Puerto Rico public-money contracts, entities, campaign finance &amp; certified ownership</p>
        </div>
      </header>

      <div style={{ display: 'contents' }} inert={covered}><StatsBar /></div>

      <div className="zip-money-content min-h-0 flex-1 p-3" inert={covered}>
        <Tabs value={tab} onValueChange={setTab} className="flex h-full flex-col">
          <div {...scrollRegion('Dashboard tabs')} className="overflow-x-auto pb-1">
            <TabsList className={`grid h-auto ${OFFLINE ? 'min-w-[880px] grid-cols-9' : 'min-w-[960px] grid-cols-12'} bg-card`}>
              <TabsTrigger value="activity" className={triggerClass}>Activity</TabsTrigger>
              <TabsTrigger value="contracts" className={triggerClass}>Contracts</TabsTrigger>
              <TabsTrigger value="leaderboards" className={triggerClass}>Top Entities</TabsTrigger>
              <TabsTrigger value="entities" className={triggerClass}>Entities</TabsTrigger>
              <TabsTrigger value="government-changes" className={triggerClass}>Gov Changes</TabsTrigger>
              <TabsTrigger value="graph" className={triggerClass}>Relationships</TabsTrigger>
              <TabsTrigger value="municipios" className={triggerClass}>Municipios</TabsTrigger>
              <TabsTrigger value="campaign-finance" className={triggerClass}>Campaign Finance</TabsTrigger>
              {!OFFLINE && <TabsTrigger value="data-sources" className={triggerClass}>Data Sources</TabsTrigger>}
              {!OFFLINE && <TabsTrigger value="api-keys" className={triggerClass}>API Keys</TabsTrigger>}
              <TabsTrigger value="ownership" className={triggerClass}>Ownership</TabsTrigger>
              {!OFFLINE && <TabsTrigger value="grid-cells" className={triggerClass}>Grid Cells</TabsTrigger>}
            </TabsList>
          </div>
          <div className="mt-2 min-h-0 flex-1 overflow-hidden rounded-lg border border-border bg-background/40">
            <TabsContent value="activity" className="m-0 h-full overflow-y-auto p-3"><ProgramTimeline producerId="moneysweep-pr" items={PROGRAM_TIMELINE} /></TabsContent>
            <TabsContent value="contracts" className="m-0 h-full"><ContractsTable /></TabsContent>
            <TabsContent value="leaderboards" className="m-0 h-full"><FinancialLeaderboards /></TabsContent>
            <TabsContent value="entities" className="m-0 h-full"><EntitiesTable /></TabsContent>
            <TabsContent value="government-changes" className="m-0 h-full"><GovernmentChanges /></TabsContent>
            <TabsContent value="graph" className="m-0 h-full"><RelationshipGraph /></TabsContent>
            <TabsContent value="municipios" className="m-0 h-full"><MunicipalityAggregates /></TabsContent>
            <TabsContent value="campaign-finance" className="m-0 h-full"><CampaignFinance /></TabsContent>
            {!OFFLINE && <TabsContent value="data-sources" className="m-0 h-full"><DataSources /></TabsContent>}
            {!OFFLINE && <TabsContent value="api-keys" className="m-0 h-full"><ApiKeysPanel /></TabsContent>}
            <TabsContent value="ownership" className="m-0 h-full"><OwnershipDeepDive /></TabsContent>
            {!OFFLINE && <TabsContent value="grid-cells" className="m-0 h-full"><GridCellProfile /></TabsContent>}
          </div>
        </Tabs>
      </div>
    </div>
  )
}
