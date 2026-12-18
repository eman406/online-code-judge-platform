import { apiRequest, buildQueryString } from './apiClient.js'

export const testCasesApi = {
  list: (token, problemId, params = {}) =>
    apiRequest(`/problems/${problemId}/test-cases${buildQueryString(params)}`, { token }),
  create: (token, problemId, data) =>
    apiRequest(`/problems/${problemId}/test-cases`, {
      token,
      method: 'POST',
      body: JSON.stringify(data),
    }),
  update: (token, testCaseId, data) =>
    apiRequest(`/test-cases/${testCaseId}`, {
      token,
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  remove: (token, testCaseId) =>
    apiRequest(`/test-cases/${testCaseId}`, {
      token,
      method: 'DELETE',
    }),
  review: (token, testCaseId, data) =>
    apiRequest(`/test-cases/${testCaseId}/review`, {
      token,
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
}
