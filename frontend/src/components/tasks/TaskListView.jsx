import { useTaskList } from '../../hooks/useTaskList'
import TaskTable from '../TaskTable'
import { EmptyState, ErrorAlert } from '../ui/Feedback'
import Pagination from '../ui/Pagination'
import { SkeletonRows } from '../ui/Skeleton'
import TaskCard from './TaskCard'

/** Paginated List (classic table) or Cards view. */
export default function TaskListView({
  variant,
  fetchTasks,
  query,
  extraDeps,
  reloadKey,
  showProject,
  hasActiveFilters,
  emptyState,
}) {
  const list = useTaskList(fetchTasks, query, extraDeps, reloadKey)
  const { data, loading, error, reload, setPage } = list

  if (error && !data) {
    return (
      <div className="p-4">
        <ErrorAlert error={error} onRetry={reload} />
      </div>
    )
  }
  if (loading && !data) return <SkeletonRows />
  if (data?.total === 0) {
    return (
      <div className="p-4">
        {hasActiveFilters ? (
          <EmptyState
            icon="🔍"
            title="No matching tasks"
            description="Try a different search term or clear the filters."
          />
        ) : (
          emptyState
        )}
      </div>
    )
  }

  return (
    <div className={loading ? 'opacity-60 transition-opacity' : ''}>
      {variant === 'cards' ? (
        <div className="grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-3">
          {data.items.map((task) => (
            <TaskCard key={task.id} task={task} showProject={showProject} />
          ))}
        </div>
      ) : (
        <TaskTable tasks={data.items} showProject={showProject} />
      )}
      <Pagination
        page={data.page}
        totalPages={data.total_pages}
        total={data.total}
        limit={data.limit}
        onPageChange={setPage}
      />
    </div>
  )
}
