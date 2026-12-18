import { screen } from '@testing-library/react'
import { Route } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { renderAt } from '../test/utils'
import Layout from './Layout'

describe('Layout', () => {
  it('credits TMDB for movie data, as its terms require', () => {
    renderAt('/', <Route element={<Layout />}><Route path="/" element={<p>Home</p>} /></Route>)

    expect(screen.getByRole('contentinfo')).toHaveTextContent(
      'This product uses the TMDB API but is not endorsed or certified by TMDB.',
    )
  })
})
