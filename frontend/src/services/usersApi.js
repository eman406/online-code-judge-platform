import { apiRequest, buildQueryString } from './apiClient.js'

export const usersApi = {
  list: (token, params = {}) =>
    apiRequest(`/users/${buildQueryString({ skip: 0, limit: 100, ...params })}`, { token }),
  get: (token, id) => apiRequest(`/users/${id}`, { token }),
  updateRole: (token, id, role) =>
    apiRequest(`/users/${id}/role`, {
      token,
      method: 'PUT',
      body: JSON.stringify({ role }),
    }),
  updateStatus: (token, id, is_active) =>
    apiRequest(`/users/${id}/status`, {
      token,
      method: 'PUT',
      body: JSON.stringify({ is_active }),
    }),
  remove: (token, id) =>
    apiRequest(`/users/${id}`, {
      token,
      method: 'DELETE',
    }),
}
