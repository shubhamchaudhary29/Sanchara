import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { page } from './test/fixtures'
import { renderApp } from './test/renderApp'
import { logInAs } from './test/utils'

beforeEach(() => {
  logInAs('user')
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(page([])))))
})

describe('app shell', () => {
  it('has one link per category, plus My bookings', () => {
    renderApp('/')

    const nav = screen.getByRole('navigation', { name: /main/i })
    const names = within(nav).getAllByRole('link').map((l) => l.textContent?.trim())
    expect(names).toEqual(['Movies', 'Trains', 'Buses', 'Flights', 'My bookings'])
  })

  it('marks the section you are in', () => {
    renderApp('/trains')

    const nav = screen.getByRole('navigation', { name: /main/i })
    expect(within(nav).getByRole('link', { name: 'Trains' })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Movies' })).not.toHaveAttribute('aria-current')
  })

  it('home is four big tiles and nothing else', () => {
    renderApp('/')

    const tiles = screen.getByRole('region', { name: /what would you like to book/i })
    const links = within(tiles).getAllByRole('link')
    expect(links.map((l) => l.getAttribute('href'))).toEqual(['/movies', '/trains', '/buses', '/flights'])
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('spinbutton')).not.toBeInTheDocument()
  })

  it.each([
    ['/movies', 'movie'],
    ['/trains', 'train'],
    ['/buses', 'bus'],
    ['/flights', 'flight'],
  ])('%s gets its own theme', (route, category) => {
    const { container } = renderApp(route)

    expect(container.querySelector(`[data-category="${category}"]`)).not.toBeNull()
    expect(container.querySelectorAll('[data-category]')).toHaveLength(1)
  })

  it('keeps the account menu out of the main navigation', async () => {
    logInAs('admin')
    renderApp('/')

    const nav = screen.getByRole('navigation', { name: /main/i })
    expect(within(nav).queryByRole('link', { name: /admin/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /admin/i })).not.toBeInTheDocument() // tucked in the menu

    await userEvent.click(screen.getByRole('button', { name: /account menu/i }))

    const menu = screen.getByRole('menu')
    expect(within(menu).getByRole('menuitem', { name: /admin/i })).toHaveAttribute('href', '/admin')
    expect(within(menu).getByRole('menuitem', { name: /^log out$/i })).toBeInTheDocument()
  })
})
