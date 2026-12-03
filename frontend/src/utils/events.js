/** Visual treatment for each event type: a glyph and a colour for its marker. */
const EVENT_META = {
  'project.created': { glyph: '+', tone: 'indigo' },
  'project.updated': { glyph: '✎', tone: 'slate' },
  'project.deleted': { glyph: '✕', tone: 'rose' },
  'member.added': { glyph: '+', tone: 'emerald' },
  'member.removed': { glyph: '−', tone: 'amber' },
  'task.created': { glyph: '+', tone: 'sky' },
  'task.updated': { glyph: '✎', tone: 'slate' },
  'task.assigned': { glyph: '→', tone: 'violet' },
  'task.unassigned': { glyph: '←', tone: 'amber' },
  'task.status_changed': { glyph: '↻', tone: 'emerald' },
  'task.deleted': { glyph: '✕', tone: 'rose' },
  'access.denied': { glyph: '!', tone: 'rose' },
  'auth.registered': { glyph: '+', tone: 'indigo' },
  'auth.login': { glyph: '→', tone: 'emerald' },
  'auth.login_failed': { glyph: '!', tone: 'rose' },
  'auth.logout': { glyph: '←', tone: 'slate' },
  'auth.token_refreshed': { glyph: '↻', tone: 'sky' },
  'auth.refresh_rejected': { glyph: '!', tone: 'amber' },
  'auth.refresh_reuse_detected': { glyph: '!', tone: 'rose' },
}

const TONES = {
  indigo: 'bg-indigo-100 text-indigo-700',
  slate: 'bg-slate-100 text-slate-600',
  rose: 'bg-rose-100 text-rose-700',
  emerald: 'bg-emerald-100 text-emerald-700',
  amber: 'bg-amber-100 text-amber-700',
  sky: 'bg-sky-100 text-sky-700',
  violet: 'bg-violet-100 text-violet-700',
}

export function eventMarker(event) {
  const meta = EVENT_META[event.event_type] ?? { glyph: '•', tone: 'slate' }
  const completed = event.event_type === 'task.status_changed' && event.details?.to === 'Completed'
  return { glyph: completed ? '✓' : meta.glyph, className: TONES[meta.tone] }
}

export const OUTCOME_STYLES = {
  denied: 'bg-rose-50 text-rose-700 ring-rose-200',
  failure: 'bg-amber-50 text-amber-700 ring-amber-200',
  success: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
}
