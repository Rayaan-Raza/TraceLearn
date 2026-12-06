/**
 * The browser tab title for each page, so the user can see where they are
 * (and tell several open tabs apart). More specific paths come first.
 */
const TITLES: Array<[RegExp, string]> = [
  [/^\/student\/?$/, 'Dashboard'],
  [/^\/student\/practice/, 'Practice'],
  [/^\/student\/classroom/, 'Classroom'],
  [/^\/student\/submissions\/[^/]+/, 'Submission'],
  [/^\/student\/submissions/, 'Submissions'],
  [/^\/student\/problem\//, 'Problem'],
  [/^\/student\/result\//, 'Result'],
  [/^\/student\/progress/, 'Progress'],
  [/^\/teacher\/?$/, 'Class Overview'],
  [/^\/teacher\/classroom\/assign/, 'Assign Problem'],
  [/^\/teacher\/classroom/, 'Classroom'],
  [/^\/teacher\/assigned\/[^/]+/, 'Assigned Problem'],
  [/^\/teacher\/assigned/, 'Assigned Problems'],
  [/^\/teacher\/misconceptions/, 'Misconceptions'],
  [/^\/teacher\/students\/[^/]+/, 'Student Details'],
  [/^\/teacher\/students/, 'Students'],
  [/^\/teacher\/submission\//, 'Submission'],
  [/^\/teacher\/research/, 'Research'],
]

export function pageTitle(pathname: string): string {
  const match = TITLES.find(([pattern]) => pattern.test(pathname))
  return match ? `${match[1]} – TraceLearn` : 'TraceLearn'
}
