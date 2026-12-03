import api, { unwrap } from './api'

export const projectService = {
  list: () => api.get('/projects').then(unwrap),
  get: (projectId) => api.get(`/projects/${projectId}`).then(unwrap),
  create: (payload) => api.post('/projects', payload).then(unwrap),
  update: (projectId, payload) => api.put(`/projects/${projectId}`, payload).then(unwrap),
  remove: (projectId) => api.delete(`/projects/${projectId}`),

  listMembers: (projectId) => api.get(`/projects/${projectId}/members`).then(unwrap),
  addMember: (projectId, payload) =>
    api.post(`/projects/${projectId}/members`, payload).then(unwrap),
  removeMember: (projectId, userId) => api.delete(`/projects/${projectId}/members/${userId}`),
}

export const activityService = {
  /** Timeline of a project, newest first. Visible to every member. */
  timeline: (projectId, params) =>
    api.get(`/projects/${projectId}/activity`, { params }).then(unwrap),
  /** Full audit log including denied attempts. Owner only. */
  auditLog: (projectId, params) =>
    api.get(`/projects/${projectId}/audit-log`, { params }).then(unwrap),
  /** The signed-in user's own security history. */
  mySecurityEvents: (params) => api.get('/audit/me', { params }).then(unwrap),
}

export const userService = {
  search: (q) => api.get('/users/search', { params: { q } }).then(unwrap),
}
