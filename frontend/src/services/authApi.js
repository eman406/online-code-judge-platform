import { apiRequest } from './apiClient.js'

export const authApi = {
  login: (email, password) => apiRequest('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (full_name, email, password) => apiRequest('/auth/register', { method: 'POST', body: JSON.stringify({ full_name, email, password }) }),
  me: (token) => apiRequest('/auth/me', { token }),
}
