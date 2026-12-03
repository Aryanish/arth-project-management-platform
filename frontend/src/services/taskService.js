import api, { unwrap } from './api'

/** Drops empty filter values so they are not sent as `?status=`. */
function cleanParams(params = {}) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== '' && value !== null && value !== undefined),
  )
}

export const taskService = {
  search: (params) => api.get('/tasks', { params: cleanParams(params) }).then(unwrap),
  listForProject: (projectId, params) =>
    api.get(`/projects/${projectId}/tasks`, { params: cleanParams(params) }).then(unwrap),
  get: (taskId) => api.get(`/tasks/${taskId}`).then(unwrap),
  create: (projectId, payload) => api.post(`/projects/${projectId}/tasks`, payload).then(unwrap),
  update: (taskId, payload) => api.patch(`/tasks/${taskId}`, payload).then(unwrap),
  remove: (taskId) => api.delete(`/tasks/${taskId}`),
}
