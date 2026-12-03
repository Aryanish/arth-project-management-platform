import { useCallback, useState } from 'react'
import ProjectTasksPanel from '../components/tasks/ProjectTasksPanel'
import { EmptyState } from '../components/ui/Feedback'
import { Card, PageHeader } from '../components/ui/Layout'
import { taskService } from '../services/taskService'

const SCOPES = [
  { id: 'mine', label: 'Assigned to me' },
  { id: 'all', label: 'All my projects' },
]

export default function MyTasksPage() {
  const [scope, setScope] = useState('mine')
  const fetchTasks = useCallback(
    (params) => taskService.search({ ...params, assignee: scope === 'mine' ? 'me' : undefined }),
    [scope],
  )

  return (
    <>
      <PageHeader
        title="My Tasks"
        description="Search and filter tasks across every project you are a member of."
        actions={
          <div className="inline-flex rounded-xl bg-slate-900/5 p-1 shadow-inner" role="tablist" aria-label="Task scope">
            {SCOPES.map((option) => (
              <button
                key={option.id}
                type="button"
                role="tab"
                aria-selected={scope === option.id}
                onClick={() => setScope(option.id)}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  scope === option.id
                    ? 'bg-surface text-slate-900 shadow-md shadow-indigo-900/10'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
        }
      />
      <Card>
        <ProjectTasksPanel
          fetchTasks={fetchTasks}
          scopeKey={scope}
          showProject
          emptyState={
            <EmptyState
              icon="🎉"
              title={scope === 'mine' ? 'Nothing assigned to you' : 'No tasks yet'}
              description={
                scope === 'mine'
                  ? 'Tasks assigned to you in any project will show up here.'
                  : 'Tasks from all your projects will show up here.'
              }
            />
          }
        />
      </Card>
    </>
  )
}
