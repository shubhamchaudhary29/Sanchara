import { Outlet } from 'react-router-dom'
import type { Category } from '../api/types'
import { categoryInfo } from '../lib/categories'
import CategoryIcon from './CategoryIcon'

/** A category's own world: its theme (CSS variables keyed by data-category) and its banner. */
export default function CategorySection({ category }: { category: Category }) {
  const info = categoryInfo(category)
  return (
    <div data-category={category} className="section-theme -mx-5 -my-8 min-h-[70vh] px-5 py-8">
      <header className="section-hero relative mb-6 flex h-24 items-center overflow-hidden rounded-[2rem] px-6 sm:mb-8 sm:h-32 sm:px-7">
        <div>
          <h1 className="text-2xl font-bold sm:text-4xl">{info.headline}</h1>
          <p className="mt-1 text-sm sm:text-base">{info.line}</p>
        </div>
        <CategoryIcon category={category} className="pointer-events-none absolute right-4 hidden h-28 w-28 opacity-25 sm:block" />
      </header>
      <Outlet />
    </div>
  )
}
