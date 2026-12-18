import { apiRequest } from './apiClient.js'

export const dashboardApi = {
  student: (token) => apiRequest('/dashboard/student', { token }),
  teacher: (token) => apiRequest('/dashboard/teacher', { token }),
  admin: (token) => apiRequest('/dashboard/admin', { token }),
}
