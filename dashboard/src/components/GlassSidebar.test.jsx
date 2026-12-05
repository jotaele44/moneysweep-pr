import { afterEach, describe, it, expect, vi } from 'vitest'
import { render, screen, cleanup } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import GlassSidebar, { NAV_GROUPS } from '@/components/GlassSidebar'
import { SIDEBAR_KEY } from '@/lib/useGlassSidebar'

// The panel only drives ?tab=; these tests pin the state it renders, not the Radix tabs.
const sidebar = (over = {}) => ({
  open: true,
  mobile: false,
  instant: false,
  opacity: 0.72,
  swipe: {},
  closeRef: { current: null },
  setOpen: vi.fn(),
  closeOnMobile: vi.fn(),
  setOpacity: vi.fn(),
  resetOpacity: vi.fn(),
  ...over,
})

const renderPanel = (props = {}) =>
  render(<GlassSidebar sidebar={sidebar()} id="app-sidebar" tab="contracts" onSelect={vi.fn()} {...props} />)

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('GlassSidebar', () => {
  it('lists every dashboard section and marks exactly one current', () => {
    renderPanel()
    const entries = NAV_GROUPS.flatMap((group) => group.items)
    for (const item of entries) expect(screen.getByRole('button', { name: item.label })).toBeTruthy()
    expect(document.querySelectorAll('[aria-current="page"]')).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'Contracts' }).getAttribute('aria-current')).toBe('page')
  })

  it('selecting a section reports its tab id and closes the overlay on mobile', async () => {
    const onSelect = vi.fn()
    const closeOnMobile = vi.fn()
    renderPanel({ onSelect, sidebar: sidebar({ closeOnMobile }) })
    await userEvent.click(screen.getByRole('button', { name: 'Campaign Finance' }))
    expect(onSelect).toHaveBeenCalledWith('campaign-finance')
    expect(closeOnMobile).toHaveBeenCalled()
  })

  it('is hidden from assistive tech and inert when closed', () => {
    const { container } = renderPanel({ sidebar: sidebar({ open: false }) })
    const aside = container.querySelector('aside')
    expect(aside.getAttribute('aria-hidden')).toBe('true')
    expect(aside.hasAttribute('inert')).toBe(true)
    expect(aside.getAttribute('data-open')).toBe('false')
  })

  it('draws the first three entries large', () => {
    renderPanel()
    expect(screen.getByRole('button', { name: 'Contracts' }).className).toContain('text-xl')
    expect(screen.getByRole('button', { name: 'Activity' }).className).toContain('text-sm')
  })

  it('adjusts and resets opacity from the settings pill', async () => {
    const s = sidebar()
    renderPanel({ sidebar: s })
    await userEvent.click(screen.getByRole('button', { name: 'Sidebar settings' }))
    const slider = screen.getByLabelText('Sidebar opacity')
    expect(slider.getAttribute('aria-valuetext')).toBe('72%')
    await userEvent.click(screen.getByRole('button', { name: 'Reset' }))
    expect(s.resetOpacity).toHaveBeenCalled()
  })

  it('persists under fd-sidebar:moneysweep-pr', () => {
    expect(SIDEBAR_KEY).toBe('fd-sidebar:moneysweep-pr')
  })

  it('has no axe violations when open', async () => {
    const { container } = renderPanel()
    const results = await axe(container, { rules: { 'color-contrast': { enabled: false } } })
    expect(results.violations).toEqual([])
  })
})
