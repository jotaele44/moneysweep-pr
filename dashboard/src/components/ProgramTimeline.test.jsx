import { describe, it, expect } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import ProgramTimeline from './ProgramTimeline'

const items = [
  { id: 'one', phase: 'NOW', title: 'Zulu intake', detail: 'Intake', category: 'Acquisition' },
  { id: 'two', phase: 'BLOCKED', title: 'Alpha receipt', detail: 'Receipt', category: 'Federation' },
]
function mount() {
  render(<MemoryRouter><ProgramTimeline items={items} producerId="timeline-accessibility-test" /></MemoryRouter>)
  return within(screen.getByRole('region', { name: 'Program timeline and upcoming work' }))
}
describe('Program activity accessible controls', () => {
  it('exposes exactly one selected filter and supports keyboard activation', async () => {
    const user = userEvent.setup()
    const view = mount()
    const all = view.getByRole('button', { name: 'ALL', exact: true, pressed: true })
    const blocked = view.getByRole('button', { name: 'BLOCKED', exact: true, pressed: false })
    blocked.focus()
    await user.keyboard('{Enter}')
    expect(blocked).toHaveAttribute('aria-pressed', 'true')
    expect(all).toHaveAttribute('aria-pressed', 'false')
    expect(view.queryByText('Zulu intake')).not.toBeInTheDocument()
    all.focus()
    await user.keyboard(' ')
    expect(view.getByText('Zulu intake')).toBeVisible()
    expect(all).toHaveAttribute('aria-pressed', 'true')
  })
  it('provides a named search and a meaningful next sort action', async () => {
    const user = userEvent.setup()
    const view = mount()
    const search = view.getByRole('textbox', { name: 'Search program activity' })
    await user.type(search, 'not found')
    expect(view.getByText('No timeline items match this filter.')).toBeVisible()
    await user.clear(search)
    const sort = view.getByRole('button', { name: 'Sort activity by name' })
    sort.focus()
    await user.keyboard('{Enter}')
    expect(view.getByRole('button', { name: 'Sort activity by priority' })).toHaveFocus()
  })
})
