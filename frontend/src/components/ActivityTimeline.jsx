import { useCallback, useState } from 'react'
import { activityService } from '../services/projectService'
import EventFeed from './EventFeed'
import { Card, CardHeader } from './ui/Layout'

const VIEWS = [
  { id: 'activity', label: 'Activity' },
  { id: 'audit', label: 'Audit log' },
]

function ViewTabs({ view, onChange }) {
  return (
    <div className="inline-flex rounded-lg bg-slate-900/5 p-1 shadow-inner" role="tablist">
      {VIEWS.map((option) => (
        <button
          key={option.id}
          type="button"
          role="tab"
          aria-selected={view === option.id}
          onClick={() => onChange(option.id)}
          className={`rounded-md px-3 py-1 text-xs font-medium transition ${
            view === option.id ? 'bg-surface text-slate-900 shadow-md shadow-indigo-900/10' : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

/**
 * The project's activity timeline. The project owner also gets an "Audit log" tab, which
 * adds security details and attempts that were denied by the access policies.
 */
export default function ActivityTimeline({ projectId, canViewAudit, reloadKey }) {
  const [view, setView] = useState('activity')
  const audit = canViewAudit && view === 'audit'

  const fetchPage = useCallback(
    (params) =>
      audit
        ? activityService.auditLog(projectId, params)
        : activityService.timeline(projectId, params),
    [projectId, audit],
  )

  return (
    <Card>
      <CardHeader
        title={audit ? 'Audit log' : 'Activity'}
        actions={canViewAudit && <ViewTabs view={view} onChange={setView} />}
      />
      {audit && (
        <p className="border-b border-slate-200/50 bg-indigo-50/50 px-4 py-2 text-xs text-slate-500 sm:px-5">
          Everything that happened in this project, including actions that were denied. Only the
          project owner can see this.
        </p>
      )}
      <EventFeed
        key={audit ? 'audit' : 'activity'}
        fetchPage={fetchPage}
        reloadKey={reloadKey}
        showSecurityMeta={audit}
        emptyTitle="No activity yet"
        emptyDescription="Changes to the project, its members and its tasks will appear here."
      />
    </Card>
  )
}
