import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  pointerWithin,
  rectIntersection,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAsync } from '../../hooks/useAsync'
import { useToast } from '../../hooks/useToast'
import { taskService } from '../../services/taskService'
import { formatDate, toDateInput, todayInput } from '../../utils/format'
import Button from '../ui/Button'
import { ErrorAlert } from '../ui/Feedback'
import { Skeleton } from '../ui/Skeleton'
import TaskCard from './TaskCard'

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const MAX_VISIBLE = 3
const LIMIT = 100

const monthFormatter = new Intl.DateTimeFormat(undefined, {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})

const CHIP_TONES = {
  Low: 'bg-sky-100 text-sky-700 ring-sky-200',
  Medium: 'bg-violet-100 text-violet-700 ring-violet-200',
  High: 'bg-rose-100 text-rose-700 ring-rose-200',
}

const dayKey = (date) => date.toISOString().slice(0, 10)

/** Six weeks starting on the Sunday on or before the 1st, so every cell of the grid is a real day. */
function gridDays(monthStart) {
  const first = new Date(
    Date.UTC(monthStart.getUTCFullYear(), monthStart.getUTCMonth(), 1 - monthStart.getUTCDay()),
  )
  return Array.from({ length: 42 }, (_, index) => {
    const day = new Date(first)
    day.setUTCDate(first.getUTCDate() + index)
    return day
  })
}

function collision(args) {
  const within = pointerWithin(args)
  return within.length ? within : rectIntersection(args)
}

function ChipBody({ task, handle, dragging = false }) {
  return (
    <div
      className={`flex items-center gap-1 rounded-md px-1.5 py-1 text-xs font-medium ring-1 ring-inset ${
        CHIP_TONES[task.priority]
      } ${task.status === 'Completed' ? 'line-through opacity-70' : ''} ${
        dragging ? 'rotate-2 shadow-xl' : ''
      }`}
    >
      {handle}
      <Link
        to={`/tasks/${task.id}`}
        draggable={false}
        title={`${task.title} (${task.priority}, ${task.status})`}
        className="min-w-0 flex-1 truncate"
      >
        {task.title}
      </Link>
    </div>
  )
}

function Chip({ task }) {
  const locked = !task.permissions?.can_update
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, isDragging } = useDraggable({
    id: task.id,
    data: { task },
    disabled: locked,
  })
  const handle = locked ? (
    <span
      role="img"
      aria-label="Only the creator or assignee can reschedule this task"
      title="Only the creator or assignee can reschedule this task"
      className="shrink-0 opacity-60"
    >
      <svg viewBox="0 0 20 20" fill="currentColor" className="h-3 w-3" aria-hidden="true">
        <path fillRule="evenodd" d="M10 1a4.5 4.5 0 0 0-4.5 4.5V9H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6a2 2 0 0 0-2-2h-.5V5.5A4.5 4.5 0 0 0 10 1Zm3 8V5.5a3 3 0 1 0-6 0V9h6Z" clipRule="evenodd" />
      </svg>
    </span>
  ) : (
    <button
      type="button"
      ref={setActivatorNodeRef}
      {...listeners}
      {...attributes}
      aria-label={`Move task ${task.title}`}
      title="Drag to reschedule"
      className="shrink-0 cursor-grab touch-none opacity-60 hover:opacity-100 active:cursor-grabbing"
    >
      <svg viewBox="0 0 20 20" fill="currentColor" className="h-3 w-3" aria-hidden="true">
        <path d="M7 4a1.25 1.25 0 1 1-2.5 0A1.25 1.25 0 0 1 7 4Zm0 6a1.25 1.25 0 1 1-2.5 0A1.25 1.25 0 0 1 7 10Zm-1.25 7.25a1.25 1.25 0 1 0 0-2.5 1.25 1.25 0 0 0 0 2.5ZM15.5 4a1.25 1.25 0 1 1-2.5 0 1.25 1.25 0 0 1 2.5 0ZM14.25 11.25a1.25 1.25 0 1 0 0-2.5 1.25 1.25 0 0 0 0 2.5Zm1.25 4.5a1.25 1.25 0 1 1-2.5 0 1.25 1.25 0 0 1 2.5 0Z" />
      </svg>
    </button>
  )
  return (
    <div ref={setNodeRef} className={isDragging ? 'opacity-40' : undefined}>
      <ChipBody task={task} handle={handle} />
    </div>
  )
}

function DayCell({ day, tasks, inMonth, today }) {
  const key = dayKey(day)
  const { setNodeRef, isOver } = useDroppable({ id: key })
  const [expanded, setExpanded] = useState(false)
  const past = key < todayInput()
  const visible = expanded ? tasks : tasks.slice(0, MAX_VISIBLE)

  return (
    <div
      ref={setNodeRef}
      role="group"
      aria-label={formatDate(day)}
      className={`min-h-28 space-y-1 border-b border-r border-slate-200/50 p-1.5 transition ${
        inMonth ? '' : 'bg-slate-900/[0.03]'
      } ${past ? 'bg-slate-900/[0.03]' : ''} ${isOver ? 'bg-indigo-500/15 ring-2 ring-inset ring-indigo-400/70' : ''}`}
    >
      <div className="flex items-center justify-between">
        <span
          className={`inline-flex h-6 min-w-6 items-center justify-center rounded-full px-1 text-xs font-medium ${
            today
              ? 'bg-indigo-600 text-white shadow-[0_0_12px_rgb(99_102_241/0.7)]'
              : inMonth
                ? 'text-slate-700'
                : 'text-slate-400'
          }`}
        >
          {day.getUTCDate()}
        </span>
      </div>
      {visible.map((task) => (
        <Chip key={task.id} task={task} />
      ))}
      {tasks.length > MAX_VISIBLE && (
        <button
          type="button"
          onClick={() => setExpanded((value) => !value)}
          className="w-full rounded px-1 text-left text-xs font-medium text-indigo-600 hover:underline"
        >
          {expanded ? 'Show less' : `+${tasks.length - MAX_VISIBLE} more`}
        </button>
      )}
    </div>
  )
}

function UnscheduledPanel({ tasks, total, loading }) {
  const { setNodeRef, isOver } = useDroppable({ id: 'unscheduled' })
  return (
    <aside
      ref={setNodeRef}
      aria-label="Unscheduled tasks"
      className={`glass rounded-2xl p-3 transition ${isOver ? 'ring-2 ring-indigo-400/60' : ''}`}
    >
      <h3 className="mb-2 flex items-center justify-between text-sm font-semibold text-slate-900">
        Unscheduled
        <span className="rounded-full bg-slate-900/10 px-2 py-0.5 text-xs font-medium text-slate-600">
          {total}
        </span>
      </h3>
      <p className="mb-3 text-xs text-slate-500">Drag a task onto a day to give it a due date, or drop one here to clear its date.</p>
      <div className="space-y-1.5">
        {loading && tasks.length === 0 && <Skeleton className="h-7 w-full" />}
        {tasks.map((task) => (
          <Chip key={task.id} task={task} />
        ))}
        {!loading && tasks.length === 0 && (
          <p className="text-xs text-slate-400">Every task has a due date.</p>
        )}
      </div>
    </aside>
  )
}

/** Month calendar of tasks by due date. Drag a task to another day to reschedule it. */
export default function TaskCalendar({ fetchTasks, query, reloadKey, showProject, onChanged }) {
  const toast = useToast()
  const [monthStart, setMonthStart] = useState(() => {
    const now = new Date()
    return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1))
  })
  const [active, setActive] = useState(null)

  const days = gridDays(monthStart)
  const from = dayKey(days[0])
  const to = dayKey(days[days.length - 1])
  const signature = JSON.stringify(query)

  const scheduled = useAsync(
    () =>
      fetchTasks({ ...query, due_from: from, due_to: to, sort_by: 'due_date', order: 'asc', limit: LIMIT }),
    [signature, from, to, reloadKey],
  )
  const unscheduled = useAsync(
    () => fetchTasks({ ...query, has_due_date: false, limit: 50 }),
    [signature, reloadKey],
  )

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 8 } }),
    useSensor(KeyboardSensor),
  )

  const byDay = {}
  for (const task of scheduled.data?.items ?? []) {
    ;(byDay[toDateInput(task.due_date)] ??= []).push(task)
  }

  const shiftMonth = (delta) =>
    setMonthStart(
      (current) => new Date(Date.UTC(current.getUTCFullYear(), current.getUTCMonth() + delta, 1)),
    )
  const goToday = () => {
    const now = new Date()
    setMonthStart(new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1)))
  }

  /** Sets the task's due date to `day` (YYYY-MM-DD), or clears it when `day` is null. */
  const reschedule = async (task, day) => {
    if (day && day < todayInput()) {
      toast.error('Due dates cannot be in the past.')
      return
    }
    const wasScheduled = Boolean(task.due_date)
    if ((wasScheduled ? toDateInput(task.due_date) : null) === day) return

    const dueDate = day ? `${day}T00:00:00Z` : null
    const moved = { ...task, due_date: dueDate }
    const previous = { scheduled: scheduled.data, unscheduled: unscheduled.data }
    const drift = (leaves, joins) => (leaves ? -1 : 0) + (joins ? 1 : 0)

    scheduled.setData(
      (data) =>
        data && {
          ...data,
          items: [...data.items.filter((item) => item.id !== task.id), ...(day ? [moved] : [])],
          total: data.total + drift(wasScheduled, Boolean(day)),
        },
    )
    unscheduled.setData(
      (data) =>
        data && {
          ...data,
          items: [...data.items.filter((item) => item.id !== task.id), ...(day ? [] : [moved])],
          total: data.total + drift(!wasScheduled, !day),
        },
    )
    try {
      const updated = await taskService.update(task.id, { due_date: dueDate })
      const merge = (data) =>
        data && { ...data, items: data.items.map((item) => (item.id === task.id ? { ...item, ...updated } : item)) }
      scheduled.setData(merge)
      unscheduled.setData(merge)
      toast.success(
        day ? `“${task.title}” is now due ${formatDate(dueDate)}` : `“${task.title}” no longer has a due date`,
      )
      onChanged?.()
    } catch (error) {
      scheduled.setData(previous.scheduled)
      unscheduled.setData(previous.unscheduled)
      toast.error(error.message || 'Could not reschedule the task')
    }
  }

  const handleDragEnd = ({ active: dragged, over }) => {
    setActive(null)
    const task = dragged.data.current?.task
    if (!task || !over) return
    reschedule(task, over.id === 'unscheduled' ? null : String(over.id))
  }

  const today = todayInput()
  const monthIndex = monthStart.getUTCMonth()
  const truncated = (scheduled.data?.total ?? 0) > LIMIT

  const agendaDays = days.filter((day) => byDay[dayKey(day)] && day.getUTCMonth() === monthIndex)

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={collision}
      onDragStart={({ active: dragged }) => setActive(dragged.data.current?.task ?? null)}
      onDragCancel={() => setActive(null)}
      onDragEnd={handleDragEnd}
    >
      <div className="space-y-4 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg font-semibold text-slate-900" aria-live="polite">
            {monthFormatter.format(monthStart)}
          </h3>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => shiftMonth(-1)} aria-label="Previous month">
              ←
            </Button>
            <Button variant="secondary" size="sm" onClick={goToday}>
              Today
            </Button>
            <Button variant="secondary" size="sm" onClick={() => shiftMonth(1)} aria-label="Next month">
              →
            </Button>
          </div>
        </div>

        {scheduled.error && <ErrorAlert error={scheduled.error} onRetry={scheduled.reload} />}
        {truncated && (
          <p role="status" className="text-xs text-amber-700">
            Showing the first {LIMIT} of {scheduled.data.total} tasks in this range. Use the filters to narrow it down.
          </p>
        )}

        <div className="grid gap-4 lg:grid-cols-[1fr_16rem]">
          <div className={scheduled.loading && !scheduled.data ? 'opacity-60' : undefined}>
            {/* Desktop month grid */}
            <div
              role="region"
              aria-label="Task calendar"
              className="glass hidden overflow-hidden rounded-2xl md:block"
            >
              <div className="grid grid-cols-7 border-b border-slate-200/50 bg-slate-900/[0.03]">
                {WEEKDAYS.map((weekday) => (
                  <div key={weekday} className="px-2 py-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {weekday}
                  </div>
                ))}
              </div>
              <div className="grid grid-cols-7">
                {days.map((day) => (
                  <DayCell
                    key={dayKey(day)}
                    day={day}
                    tasks={byDay[dayKey(day)] ?? []}
                    inMonth={day.getUTCMonth() === monthIndex}
                    today={dayKey(day) === today}
                  />
                ))}
              </div>
            </div>

            {/* Mobile agenda */}
            <div className="space-y-4 md:hidden" aria-label="Agenda">
              {agendaDays.length === 0 && (
                <p className="glass rounded-2xl p-4 text-sm text-slate-500">No tasks are due this month.</p>
              )}
              {agendaDays.map((day) => (
                <section key={dayKey(day)}>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    {formatDate(day)}
                  </h4>
                  <div className="space-y-2">
                    {byDay[dayKey(day)].map((task) => (
                      <TaskCard key={task.id} task={task} showProject={showProject} />
                    ))}
                  </div>
                </section>
              ))}
            </div>
          </div>

          <UnscheduledPanel
            tasks={unscheduled.data?.items ?? []}
            total={unscheduled.data?.total ?? 0}
            loading={unscheduled.loading}
          />
        </div>
      </div>
      <DragOverlay dropAnimation={{ duration: 200 }}>
        {active ? <ChipBody task={active} dragging /> : null}
      </DragOverlay>
    </DndContext>
  )
}
