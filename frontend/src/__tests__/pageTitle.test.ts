import { describe, expect, it } from 'vitest'
import { pageTitle } from '../lib/pageTitle'

describe('pageTitle', () => {
  it('names each top-level page', () => {
    expect(pageTitle('/student')).toBe('Dashboard – TraceLearn')
    expect(pageTitle('/student/practice')).toBe('Practice – TraceLearn')
    expect(pageTitle('/teacher')).toBe('Class Overview – TraceLearn')
    expect(pageTitle('/teacher/research')).toBe('Research – TraceLearn')
  })

  it('prefers the more specific page', () => {
    expect(pageTitle('/student/submissions/12')).toBe('Submission – TraceLearn')
    expect(pageTitle('/student/submissions')).toBe('Submissions – TraceLearn')
    expect(pageTitle('/teacher/classroom/assign')).toBe('Assign Problem – TraceLearn')
    expect(pageTitle('/teacher/students/7')).toBe('Student Details – TraceLearn')
  })

  it('falls back to the app name', () => {
    expect(pageTitle('/somewhere-else')).toBe('TraceLearn')
  })
})
