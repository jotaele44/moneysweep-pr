import { useQuery } from '@tanstack/react-query'
import {
  getHealth, getContracts, getEntities, getEdges, getMunicipalities, getStats,
  getGovernmentChanges, getGovernmentChangeCandidates, getGovernmentChangeSummary,
  getCampaignFinanceSummary, getCampaignFinanceContributions,
  getCampaignFinanceEntities, getCampaignFinanceReports,
  getApiKeys,
  getOwnershipDeepDive, getOwnershipDeepDiveStatus,
  getGridV2Identity, getGridV2CellProfile,
} from '@/lib/api'

export const useHealth = () => useQuery({ queryKey: ['health'], queryFn: getHealth, refetchInterval: 15_000 })
export const useStats = () => useQuery({ queryKey: ['stats'], queryFn: getStats })
export const useContracts = (filters = {}) =>
  useQuery({ queryKey: ['contracts', filters], queryFn: () => getContracts(filters) })
export const useEntities = (filters = {}) =>
  useQuery({ queryKey: ['entities', filters], queryFn: () => getEntities(filters) })
export const useEdges = (filters = {}) =>
  useQuery({ queryKey: ['edges', filters], queryFn: () => getEdges(filters) })
export const useMunicipalities = () => useQuery({ queryKey: ['municipalities'], queryFn: getMunicipalities })
export const useGovernmentChanges = (filters = {}) =>
  useQuery({ queryKey: ['government-changes', filters], queryFn: () => getGovernmentChanges(filters) })
export const useGovernmentChangeCandidates = (filters = {}) =>
  useQuery({ queryKey: ['government-change-candidates', filters], queryFn: () => getGovernmentChangeCandidates(filters) })
export const useGovernmentChangeSummary = () =>
  useQuery({ queryKey: ['government-change-summary'], queryFn: getGovernmentChangeSummary })

export const useCampaignFinanceSummary = () =>
  useQuery({ queryKey: ['campaign-finance-summary'], queryFn: getCampaignFinanceSummary })
export const useCampaignFinanceContributions = (filters = {}) =>
  useQuery({
    queryKey: ['campaign-finance-contributions', filters],
    queryFn: () => getCampaignFinanceContributions(filters),
  })
export const useCampaignFinanceEntities = (filters = {}) =>
  useQuery({
    queryKey: ['campaign-finance-entities', filters],
    queryFn: () => getCampaignFinanceEntities(filters),
  })
export const useCampaignFinanceReports = (filters = {}) =>
  useQuery({
    queryKey: ['campaign-finance-reports', filters],
    queryFn: () => getCampaignFinanceReports(filters),
  })

export const useApiKeys = () => useQuery({ queryKey: ['api-keys'], queryFn: getApiKeys })

export const useOwnershipDeepDiveStatus = () =>
  useQuery({ queryKey: ['ownership-deep-dive-status'], queryFn: getOwnershipDeepDiveStatus })
export const useOwnershipDeepDive = (ticker = 'BPOP') =>
  useQuery({
    queryKey: ['ownership-deep-dive', ticker],
    queryFn: () => getOwnershipDeepDive(ticker),
    enabled: ticker === 'BPOP',
  })

export const useGridV2Identity = (level) =>
  useQuery({
    queryKey: ['grid-v2-identity', level],
    queryFn: () => getGridV2Identity(level),
    enabled: Boolean(level),
  })
// A profile 503 is a deterministic fail-closed verdict, so it is shown at once
// rather than retried; the view offers an explicit Retry.
export const useGridV2CellProfile = (level, cellId) =>
  useQuery({
    queryKey: ['grid-v2-cell-profile', level, cellId],
    queryFn: () => getGridV2CellProfile(level, cellId),
    enabled: Boolean(level && cellId),
    retry: false,
  })
