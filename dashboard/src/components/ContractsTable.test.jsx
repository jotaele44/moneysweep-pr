import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ContractsTable from './ContractsTable'
import { useContracts } from '@/lib/hooks'

vi.mock('@/lib/hooks', () => ({
  useContracts: vi.fn(),
}))

// The first render pays for importing the Radix dialog and the federation
// components, and role queries walk the whole table; under a parallel run that
// can outlast the 5 s default on its own.
vi.setConfig({ testTimeout: 20_000 })

const query = (data) => ({
  data,
  dataUpdatedAt: Date.now(),
  error: null,
  fetchStatus: 'idle',
  isError: false,
  isFetching: false,
  isLoading: false,
  isPending: false,
  isStale: false,
  refetch: vi.fn(),
})

const contract = (over) => ({
  contractId: 'id-1',
  contractNumber: 'C-001',
  awardingName: 'Department of Education',
  contractorName: 'Acme Builders',
  municipality: 'Ponce',
  awardAmount: 1000,
  status: 'active',
  ...over,
})

const CONTRACTS = [
  contract(),
  contract({
    contractId: 'id-2',
    contractNumber: 'C-002',
    awardingName: 'Department of Health',
    contractorName: 'Borinquen Supply',
  }),
]

const row = (number) => screen.getByRole('button', { name: new RegExp(number) })
const filterInput = () => screen.getByRole('textbox', { name: 'Filter contracts by awarding agency' })

describe('ContractsTable', () => {
  beforeEach(() => {
    useContracts.mockReturnValue(query(CONTRACTS))
  })

  // The sheet is controlled and has no Radix trigger, so without an explicit
  // onCloseAutoFocus the dialog closes with focus left on <body> and a keyboard
  // user loses their place in the table.
  describe('detail sheet focus', () => {
    it('returns focus to the row that was clicked', async () => {
      const user = userEvent.setup()
      render(<ContractsTable />)

      await user.click(row('C-002'))
      expect(await screen.findByRole('dialog')).toBeInTheDocument()

      await user.keyboard('{Escape}')

      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(row('C-002')).toHaveFocus()
    })

    it('returns focus to the row that was opened from the keyboard', async () => {
      const user = userEvent.setup()
      render(<ContractsTable />)

      row('C-001').focus()
      await user.keyboard('{Enter}')
      expect(await screen.findByRole('dialog')).toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Close' }))

      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(row('C-001')).toHaveFocus()
    })

    it('falls back to the agency input when the opening row is gone', async () => {
      const user = userEvent.setup()
      const { rerender } = render(<ContractsTable />)

      await user.click(row('C-002'))
      expect(await screen.findByRole('dialog')).toBeInTheDocument()

      // A refetch drops the contract while its sheet is still open.
      useContracts.mockReturnValue(query([CONTRACTS[0]]))
      rerender(<ContractsTable />)

      await user.keyboard('{Escape}')

      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(filterInput()).toHaveFocus()
    })
  })

  describe('agency filtering', () => {
    it('treats a whitespace-only value as no filtering', async () => {
      const user = userEvent.setup()
      render(<ContractsTable />)

      await user.type(filterInput(), '   ')

      expect(filterInput()).toHaveValue('   ')
      expect(screen.getByText('2 contracts')).toBeInTheDocument()
      expect(row('C-001')).toBeInTheDocument()
      expect(row('C-002')).toBeInTheDocument()
    })

    it('ignores surrounding whitespace and case when filtering', async () => {
      const user = userEvent.setup()
      render(<ContractsTable />)

      await user.type(filterInput(), '  HEALTH ')

      expect(screen.getByText('1 contracts')).toBeInTheDocument()
      expect(row('C-002')).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: /C-001/ })).not.toBeInTheDocument()
    })
  })
})
