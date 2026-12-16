import { apiRequest } from './apiClient.js'

export const usersApi = {
  list: (token, params = {}) => {
    const query = new URLSearchParams({ skip: '0', limit: '100', ...params })
    return apiRequest(`/users/?${query}`, { token })
  },
  updateRole: (token, id, role) => apiRequest(`/users/${id}/role`, { token, method: 'PUT', body: JSON.stringify({ role }) }),
  updateStatus: (token, id, is_active) => apiRequest(`/users/${id}/status`, { token, method: 'PUT', body: JSON.stringify({ is_active }) }),
  remove: (token, id) => apiRequest(`/users/${id}`, { token, method: 'DELETE' }),
}
