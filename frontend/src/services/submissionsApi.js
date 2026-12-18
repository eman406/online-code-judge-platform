import { apiRequest, buildQueryString } from './apiClient.js'

export const submissionsApi = {
  languages: () => apiRequest('/submissions/languages'),
  sampleRun: (token, problemId, data) =>
    apiRequest(`/submissions/problems/${problemId}/run`, {
      token,
      method: 'POST',
      body: JSON.stringify(data),
    }),
  create: (token, data) =>
    apiRequest('/submissions/', {
      token,
      method: 'POST',
      body: JSON.stringify(data),
    }),
  list: (token, params = {}) =>
    apiRequest(`/submissions/${buildQueryString(params)}`, { token }),
  get: (token, submissionId) =>
    apiRequest(`/submissions/${submissionId}`, { token }),
  overrideScore: (token, submissionId, data) =>
    apiRequest(`/submissions/${submissionId}/override`, {
      token,
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  setRelease: (token, submissionId, is_released) =>
    apiRequest(`/submissions/${submissionId}/release`, {
      token,
      method: 'PATCH',
      body: JSON.stringify({ is_released }),
    }),
  bulkRelease: (token, problemId, is_released) =>
    apiRequest(`/submissions/problems/${problemId}/release-results`, {
      token,
      method: 'POST',
      body: JSON.stringify({ is_released }),
    }),
  triggerAiEvaluate: (token, submissionId) =>
    apiRequest(`/submissions/${submissionId}/ai-evaluate`, {
      token,
      method: 'POST',
    }),
}
