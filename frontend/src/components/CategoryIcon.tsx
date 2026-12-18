import type { Category } from '../api/types'

/** Simple, original line icons. Decorative: the text next to them carries the meaning. */
export default function CategoryIcon({ category, className = 'h-6 w-6' }: { category: Category; className?: string }) {
  const common = {
    className,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true,
    focusable: false,
  }
  switch (category) {
    case 'movie':
      return (
        <svg {...common}>
          <rect x="3" y="8" width="18" height="12" rx="2" />
          <path d="M3 8l3.5-4.5 3 1.5L7 8M10 8l3-4 3 1.5L13.5 8M17 8l2.5-3.5L21 6" />
        </svg>
      )
    case 'train':
      return (
        <svg {...common}>
          <rect x="5" y="3" width="14" height="14" rx="3" />
          <path d="M5 10h14M9 14h.01M15 14h.01M8 21l2-4M16 21l-2-4" />
        </svg>
      )
    case 'bus':
      return (
        <svg {...common}>
          <rect x="4" y="3" width="16" height="15" rx="2.5" />
          <path d="M4 9h16M8 14h.01M16 14h.01M7 18v3M17 18v3" />
        </svg>
      )
    case 'flight':
      return (
        <svg {...common}>
          <path d="M21 15.5l-8-4.5V5a1.5 1.5 0 00-3 0v6l-8 4.5V17l8-2.5V19l-2.5 1.5V22L12 21l4.5 1v-1.5L14 19v-4.5l7 2.5z" />
        </svg>
      )
  }
}
