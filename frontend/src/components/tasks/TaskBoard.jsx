import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  pointerWithin,
  rectIntersection,
  useDroppable,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTaskBoard } from '../../hooks/useTaskBoard'
import { useToast } from '../../hooks/useToast'
import { missingForCompletion } from '../../utils/tasks'
import Button from '../ui/Button'
import { ErrorAlert } from '../ui/Feedback'
import { SkeletonBoard } from '../ui/Skeleton'
import QuickAddTask from './QuickAddTask'
import TaskCard, { DraggableTaskCard, TaskCardBody } from './TaskCard'

const COLUMNS = [
  { status: 'Todo', dot: 'bg-slate-400', tint: 'from-slate-400/15' },
  { status: 'In Progress', dot: 'bg-amber-500', tint: 'from-amber-400/20' },
  { status: 'Completed', dot: 'bg-emerald-500', tint: 'from-emerald-400/20' },
]

function collision(args) {
  const within = pointerWithin(args)
  return within.length ? within : rectIntersection(args)
}

function Column({ meta, column, showProject, projectId, canQuickAdd, onLoadMore, onCreated, onError }) {
  const { setNodeRef, isOver } = useDroppable({ id: meta.status })
  const showSkeleton = column.loading && column.items.length === 0

  return (
    <section
      ref={setNodeRef}
      aria-label={`${meta.status} column`}
      className={`flex min-h-48 min-w-72 flex-1 flex-col rounded-2xl bg-gradient-to-b ${meta.tint} to-transparent p-3 ring-1 ring-inset transition ${
        isOver ? 'ring-2 ring-indigo-400/70 bg-indigo-500/10' : 'ring-slate-900/5'
      }`}
    >
      <header className="mb-3 flex items-center gap-2 px-1">
        <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${meta.dot}`} />
        <h3 className="text-sm font-semibold text-slate-900">{meta.status}</h3>
        <span
          aria-label={`${column.total} tasks`}
          className="ml-auto rounded-full bg-slate-900/10 px-2 py-0.5 text-xs font-medium text-slate-600"
        >
          {column.total}
        </span>
      </header>

      <div className="flex flex-1 flex-col gap-3">
        {showSkeleton && <p className="px-1 text-xs text-slate-400">Loading…</p>}
        {column.error && column.items.length === 0 && <ErrorAlert error={column.error} />}
        {column.items.map((task) => (
          <DraggableTaskCard key={task.id} task={task} showProject={showProject} />
        ))}
        {!column.loading && !column.error && column.items.length === 0 && (
          <p className="rounded-xl border border-dashed border-slate-300/70 px-3 py-6 text-center text-xs text-slate-400">
            Drop tasks here
          </p>
        )}
        {column.page < column.totalPages && (
          <Button variant="secondary" size="sm" loading={column.loading} onClick={onLoadMore}>
            Load more
          </Button>
        )}
      </div>

      {canQuickAdd && meta.status !== 'Completed' && (
        <div className="mt-3">
          <QuickAddTask projectId={projectId} status={meta.status} onCreated={onCreated} onError={onError} />
        </div>
      )}
    </section>
  )
}

/** Kanban board: drag a card to another column to change its status. */
export default function TaskBoard({ fetchTasks, query, reloadKey, showProject, projectId, canCreate, onChanged }) {
  const toast = useToast()
  const navigate = useNavigate()
  const { columns, loadMore, reloadColumn, moveTask } = useTaskBoard(fetchTasks, query, reloadKey)
  const [active, setActive] = useState(null)

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 8 } }),
    useSensor(KeyboardSensor),
  )

  const handleDragEnd = async ({ active: dragged, over }) => {
    setActive(null)
    const task = dragged.data.current?.task
    const status = over?.id
    if (!task || !status || status === task.status) return

    if (status === 'Completed') {
      const missing = missingForCompletion(task)
      if (missing.length) {
        toast.error(`“${task.title}” can't be completed yet. Missing: ${missing.join(', ')}.`, {
          action: { label: 'Open task', onClick: () => navigate(`/tasks/${task.id}`) },
        })
        return
      }
    }

    try {
      await moveTask(task, status)
      toast.success(`Moved “${task.title}” to ${status}`)
      onChanged?.()
    } catch (error) {
      toast.error(error.message || 'Could not move the task', {
        action: { label: 'Open task', onClick: () => navigate(`/tasks/${task.id}`) },
      })
    }
  }

  const anyLoaded = Object.values(columns).some((column) => !column.loading)
  if (!anyLoaded) return <SkeletonBoard />

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={collision}
      onDragStart={({ active: dragged }) => setActive(dragged.data.current?.task ?? null)}
      onDragCancel={() => setActive(null)}
      onDragEnd={handleDragEnd}
    >
      <div className="flex gap-4 overflow-x-auto p-4 [scrollbar-width:thin]">
        {COLUMNS.map((meta) => (
          <Column
            key={meta.status}
            meta={meta}
            column={columns[meta.status]}
            showProject={showProject}
            projectId={projectId}
            canQuickAdd={canCreate && Boolean(projectId)}
            onLoadMore={() => loadMore(meta.status)}
            onCreated={(task) => {
              toast.success(`Task "${task.title}" created`)
              reloadColumn('Todo')
              if (task.status !== 'Todo') reloadColumn(task.status)
              onChanged?.()
            }}
            onError={(error) => toast.error(error.message)}
          />
        ))}
      </div>
      <DragOverlay dropAnimation={{ duration: 200 }}>
        {active ? <TaskCardBody task={active} showProject={showProject} dragging /> : null}
      </DragOverlay>
    </DndContext>
  )
}

export { TaskCard }
