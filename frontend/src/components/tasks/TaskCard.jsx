import { useDraggable } from '@dnd-kit/core'
import { Link } from 'react-router-dom'
import { Avatar, PriorityBadge } from '../ui/Badges'
import DueChip from '../ui/DueChip'

const ACCENT = { Low: 'bg-sky-400', Medium: 'bg-violet-400', High: 'bg-rose-500' }

const LOCK_MESSAGE = 'Only the task creator or the assignee can move this task'

function GripIcon() {
  return (
    <svg viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4" aria-hidden="true">
      <path d="M7 4a1.25 1.25 0 1 1-2.5 0A1.25 1.25 0 0 1 7 4Zm0 6a1.25 1.25 0 1 1-2.5 0A1.25 1.25 0 0 1 7 10Zm-1.25 7.25a1.25 1.25 0 1 0 0-2.5 1.25 1.25 0 0 0 0 2.5ZM15.5 4a1.25 1.25 0 1 1-2.5 0 1.25 1.25 0 0 1 2.5 0ZM14.25 11.25a1.25 1.25 0 1 0 0-2.5 1.25 1.25 0 0 0 0 2.5Zm1.25 4.5a1.25 1.25 0 1 1-2.5 0 1.25 1.25 0 0 1 2.5 0Z" />
    </svg>
  )
}

function LockIcon() {
  return (
    <svg viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4" aria-hidden="true">
      <path fillRule="evenodd" d="M10 1a4.5 4.5 0 0 0-4.5 4.5V9H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6a2 2 0 0 0-2-2h-.5V5.5A4.5 4.5 0 0 0 10 1Zm3 8V5.5a3 3 0 1 0-6 0V9h6Z" clipRule="evenodd" />
    </svg>
  )
}

/** The visual card. Used on the board, in the drag overlay and in the Cards grid. */
export function TaskCardBody({ task, showProject, handle, dragging = false }) {
  return (
    <div
      className={`glass relative overflow-hidden rounded-xl transition ${
        dragging ? 'rotate-2 scale-[1.03] shadow-2xl ring-2 ring-indigo-400/60' : 'lift'
      }`}
    >
      <span aria-hidden="true" className={`absolute inset-y-0 left-0 w-1 ${ACCENT[task.priority]}`} />
      {handle}
      <Link
        to={`/tasks/${task.id}`}
        draggable={false}
        className="block space-y-2 py-3 pl-4 pr-10 focus-visible:outline-2 focus-visible:outline-indigo-500"
      >
        <p className="break-words text-sm font-semibold text-slate-900">{task.title}</p>
        {task.description && (
          <p className="line-clamp-2 text-xs text-slate-500">{task.description}</p>
        )}
        <div className="flex flex-wrap items-center gap-1.5">
          <PriorityBadge priority={task.priority} />
          <DueChip task={task} />
        </div>
        <div className="flex items-center justify-between gap-2 pt-0.5 text-xs text-slate-500">
          <span className="truncate">{showProject ? task.project.name : `By ${task.creator.name}`}</span>
          {task.assignee ? (
            <Avatar name={task.assignee.name} size="sm" />
          ) : (
            <span className="italic text-slate-400">Unassigned</span>
          )}
        </div>
      </Link>
    </div>
  )
}

/** A card that can be dragged between board columns. The grip is the only drag handle. */
export function DraggableTaskCard({ task, showProject }) {
  const locked = !task.permissions?.can_update
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, isDragging } = useDraggable({
    id: task.id,
    data: { task },
    disabled: locked,
  })

  const handle = locked ? (
    <span
      title={LOCK_MESSAGE}
      aria-label={LOCK_MESSAGE}
      role="img"
      className="absolute right-2 top-2 rounded-md p-1 text-slate-400"
    >
      <LockIcon />
    </span>
  ) : (
    <button
      type="button"
      ref={setActivatorNodeRef}
      {...listeners}
      {...attributes}
      aria-label={`Move task ${task.title}`}
      title="Drag to change status"
      className="absolute right-2 top-2 cursor-grab touch-none rounded-md p-1 text-slate-400 transition hover:bg-slate-900/5 hover:text-slate-700 active:cursor-grabbing"
    >
      <GripIcon />
    </button>
  )

  return (
    <div ref={setNodeRef} className={isDragging ? 'opacity-40' : undefined}>
      <TaskCardBody task={task} showProject={showProject} handle={handle} />
    </div>
  )
}

export default function TaskCard({ task, showProject }) {
  return <TaskCardBody task={task} showProject={showProject} />
}
