import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HintHistory } from '../components/HintHistory'

const hint = (level: number, text: string) => ({ level, text, max_level: 3, misconception_id: 'CPP_LOOP_BOUNDARY' })

describe('HintHistory', () => {
  it('keeps earlier hints visible after later ones are revealed, in level order', () => {
    render(<HintHistory hints={[hint(3, 'third'), hint(1, 'first'), hint(2, 'second')]} />)
    const items = screen.getAllByRole('listitem').map((li) => li.textContent)
    expect(items).toHaveLength(3)
    expect(items[0]).toContain('first')
    expect(items[1]).toContain('second')
    expect(items[2]).toContain('third')
  })

  it('shows only the hints that were revealed', () => {
    render(<HintHistory hints={[hint(2, 'second')]} />)
    expect(screen.getAllByRole('listitem')).toHaveLength(1)
    expect(screen.getByText('Hint 2 · Concept reminder')).toBeTruthy()
  })
})
