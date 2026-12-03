import api, { unwrap } from './api'

export const authService = {
  register: (payload) => api.post('/auth/register', payload).then(unwrap),
  login: (credentials) => api.post('/auth/login', credentials).then(unwrap),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me').then(unwrap),
}
