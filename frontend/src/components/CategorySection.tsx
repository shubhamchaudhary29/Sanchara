import { Outlet } from 'react-router-dom'
import type { Category } from '../api/types'
import { categoryInfo } from '../lib/categories'
import CategoryIcon from './CategoryIcon'

/** A category's own world: its theme (CSS variables keyed by data-category) and its banner. */
export default function CategorySection({ category }: { category: Category }) {
  const info = categoryInfo(category)
  return (
    <div data-category={category} className="section-theme -mx-5 -my-8 min-h-[70vh] px-5 py-8">
      <header className="section-hero relative mb-8 flex h-32 items-center overflow-hidden rounded-[2rem] px-7 sm:h-40">
        <div>
          <h1 className="text-3xl font-bold sm:text-4xl">{info.headline}</h1>
          <p className="mt-1">{info.line}</p>
        </div>
        <CategoryIcon category={category} className="pointer-events-none absolute right-4 h-28 w-28 opacity-25 sm:h-36 sm:w-36" />
      </header>
      <Outlet />
    </div>
  )
}
