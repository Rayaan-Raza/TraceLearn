import type { Hint } from '../api/types'

const LEVEL_TITLES: Record<number, string> = { 1: 'Guiding question', 2: 'Concept reminder', 3: 'Where to look' }

/** Every hint revealed so far, oldest level first, so earlier hints stay readable. */
export function HintHistory({ hints }: { hints: Hint[] }) {
  const ordered = [...hints].sort((a, b) => a.level - b.level)
  return (
    <ol style={{ listStyle: 'none', padding: 0, margin: 0 }}>
      {ordered.map((h) => (
        <li key={h.level}>
          <div className="card-label" style={{ marginTop: '0.75rem' }}>
            {`Hint ${h.level} · ${LEVEL_TITLES[h.level] ?? 'Hint'}`}
          </div>
          <blockquote className="quote">{h.text}</blockquote>
        </li>
      ))}
    </ol>
  )
}
