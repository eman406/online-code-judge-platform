import assert from 'node:assert/strict'
import test from 'node:test'

// Provide minimal Vite env shim when running under Node.js
globalThis.importMetaEnv = {}

import { ApiError, apiRequest, buildQueryString } from '../src/services/apiClient.js'
import { authApi } from '../src/services/authApi.js'
import { dashboardApi } from '../src/services/dashboardApi.js'
import { problemsApi } from '../src/services/problemsApi.js'
import { submissionsApi } from '../src/services/submissionsApi.js'
import { testCasesApi } from '../src/services/testCasesApi.js'
import { usersApi } from '../src/services/usersApi.js'

function mockFetchOnce(status, body) {
  const calls = []
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options })
    return {
      ok: status >= 200 && status < 300,
      status,
      headers: {
        get: () => 'application/json',
      },
      json: async () => body,
    }
  }
  return calls
}

test('buildQueryString omits empty, null, undefined, and all values', () => {
  const qs = buildQueryString({
    skip: 0,
    limit: 20,
    difficulty: 'all',
    search: '',
    empty: null,
    missing: undefined,
  })
  assert.equal(qs, '?skip=0&limit=20')
})

test('apiRequest formats FastAPI 422 array errors cleanly', async () => {
  mockFetchOnce(422, {
    detail: [
      { loc: ['body', 'override_score'], msg: 'Input should be less than or equal to 100' },
    ],
  })
  await assert.rejects(
    () => apiRequest('/submissions/1/override', { token: 'tok', method: 'PATCH', body: '{}' }),
    (err) => {
      assert.ok(err instanceof ApiError)
      assert.equal(err.status, 422)
      assert.match(err.message, /override_score: Input should be less than or equal to 100/)
      return true
    },
  )
})

test('authApi, problemsApi, testCasesApi, submissionsApi, dashboardApi, and usersApi hit exact backend routes', async () => {
  const calls = mockFetchOnce(200, { ok: true })
  await authApi.verifyEmail('abc-token')
  await authApi.forgotPassword('user@example.com')
  await problemsApi.list('t1', { skip: 0, limit: 20, difficulty: 'easy' })
  await problemsApi.publish('t1', 5)
  await testCasesApi.review('t1', 9, { approval_status: 'approved' })
  await submissionsApi.sampleRun('t1', 5, { language: 'python', source_code: 'print(1)' })
  await submissionsApi.create('t1', { problem_id: 5, language: 'python', source_code: 'print(1)' })
  await dashboardApi.admin('t1')
  await usersApi.updateStatus('t1', 3, false)

  const paths = calls.map((c) => new URL(c.url).pathname + new URL(c.url).search)
  assert.deepEqual(paths, [
    '/auth/verify-email',
    '/auth/forgot-password',
    '/problems/?skip=0&limit=20&difficulty=easy',
    '/problems/5/publish',
    '/test-cases/9/review',
    '/submissions/problems/5/run',
    '/submissions/',
    '/dashboard/admin',
    '/users/3/status',
  ])
  assert.equal(calls[2].options.headers.get('Authorization'), 'Bearer t1')
})
