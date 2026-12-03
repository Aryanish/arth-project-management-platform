import api, { unwrap } from './api'

export const dashboardService = {
  stats: () => api.get('/dashboard/stats').then(unwrap),
}
