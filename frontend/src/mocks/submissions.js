export const demoSubmissions = [
  { id: 'S-2048', problem: 'Pair Sum', language: 'python', verdict: 'Accepted', score: '100 / 100', submitted: 'Today · 10:42 AM', time: '24 ms', memory: '14 MB' },
  { id: 'S-2044', problem: 'Balanced Brackets', language: 'cpp', verdict: 'Wrong Answer', score: '60 / 100', submitted: 'Yesterday · 4:18 PM', time: '8 ms', memory: '2 MB' },
  { id: 'S-2037', problem: 'Pair Sum', language: 'javascript', verdict: 'Accepted', score: '100 / 100', submitted: 'Dec 12 · 1:06 PM', time: '31 ms', memory: '18 MB' },
]

export const mockSubmissionStore = [...demoSubmissions]

export function addMockSubmission(submission) {
  mockSubmissionStore.unshift(submission)
}
