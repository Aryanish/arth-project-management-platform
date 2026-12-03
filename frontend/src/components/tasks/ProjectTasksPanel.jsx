import { useTaskFilters } from '../../hooks/useTaskFilters'
import { useViewPreference } from '../../hooks/useViewPreference'
import TaskFilters from '../TaskFilters'
import TaskBoard from './TaskBoard'
import TaskCalendar from './TaskCalendar'
import TaskListView from './TaskListView'
import ViewSwitcher from './ViewSwitcher'

/**
 * Filters plus the selected task view (Board, List, Cards or Calendar). Only the active
 * view is mounted, so only it fetches data.
 *
 * - `fetchTasks(params)` returns a paginated payload for the current scope.
 * - `scopeKey` changes when that scope does (a different project, "assigned to me", …).
 * - `reloadKey` bumps to refetch (e.g. after a task was created elsewhere).
 * - `onChanged` is called after the panel itself changed a task (move, reschedule, quick add).
 */
export default function ProjectTasksPanel({
  fetchTasks,
  scopeKey,
  reloadKey = 0,
  showProject = false,
  projectId,
  canCreate = false,
  onChanged,
  emptyState,
}) {
  const [view, setView] = useViewPreference()
  const { filters, query, updateFilter, resetFilters, hasActiveFilters } = useTaskFilters()

  const shared = { fetchTasks, query, reloadKey, showProject, onChanged }

  return (
    <>
      <div className="flex flex-col gap-2 border-b border-slate-200/50 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 flex-1">
          <TaskFilters
            filters={filters}
            onChange={updateFilter}
            onReset={resetFilters}
            hasActiveFilters={hasActiveFilters}
            hideStatus={view === 'board'}
          />
        </div>
        <div className="px-4 pb-3 sm:pb-0 sm:pr-4">
          <ViewSwitcher view={view} onChange={setView} />
        </div>
      </div>

      {view === 'board' && (
        <TaskBoard {...shared} key={scopeKey} projectId={projectId} canCreate={canCreate} />
      )}
      {view === 'calendar' && <TaskCalendar {...shared} key={scopeKey} />}
      {(view === 'list' || view === 'cards') && (
        <TaskListView
          {...shared}
          variant={view}
          extraDeps={[scopeKey]}
          hasActiveFilters={hasActiveFilters}
          emptyState={emptyState}
        />
      )}
    </>
  )
}
