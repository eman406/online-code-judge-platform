import { apiRequest, buildQueryString } from './apiClient.js'

export const problemsApi = {
  list: (token, params = {}) =>
    apiRequest(`/problems/${buildQueryString(params)}`, { token }),
  get: (token, problemId) =>
    apiRequest(`/problems/${problemId}`, { token }),
  create: (token, data) =>
    apiRequest('/problems/', {
      token,
      method: 'POST',
      body: JSON.stringify(data),
    }),
  update: (token, problemId, data) =>
    apiRequest(`/problems/${problemId}`, {
      token,
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  remove: (token, problemId) =>
    apiRequest(`/problems/${problemId}`, {
      token,
      method: 'DELETE',
    }),
  publish: (token, problemId) =>
    apiRequest(`/problems/${problemId}/publish`, {
      token,
      method: 'POST',
    }),
  unpublish: (token, problemId) =>
    apiRequest(`/problems/${problemId}/unpublish`, {
      token,
      method: 'POST',
    }),
}
