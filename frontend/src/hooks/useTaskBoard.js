import { useCallback, useEffect, useRef, useState } from 'react'
import { taskService } from '../services/taskService'
import { TASK_STATUSES } from '../utils/constants'

const COLUMN_PAGE_SIZE = 50

const emptyColumn = () => ({ items: [], total: 0, page: 0, totalPages: 0, loading: true, error: null })
const emptyColumns = () => Object.fromEntries(TASK_STATUSES.map((status) => [status, emptyColumn()]))

/**
 * Board state: one list per status. Moving a card updates the board immediately, calls the
 * API, and restores the previous state if the server refuses (policy or validation).
 */
export function useTaskBoard(fetchTasks, query, reloadKey) {
  const [columns, setColumns] = useState(emptyColumns)
  const generation = useRef(0)
  // Callers pass an inline function; keep the latest one without re-triggering loads.
  const fetchRef = useRef(fetchTasks)
  useEffect(() => {
    fetchRef.current = fetchTasks
  })
  const signature = JSON.stringify(query)

  const loadColumn = useCallback(
    async (status, page, id) => {
      setColumns((current) => ({
        ...current,
        [status]: { ...current[status], loading: true, error: null },
      }))
      try {
        const data = await fetchRef.current({
          ...JSON.parse(signature),
          status,
          page,
          limit: COLUMN_PAGE_SIZE,
        })
        if (id !== generation.current) return
        setColumns((current) => {
          const known = new Set(page === 1 ? [] : current[status].items.map((task) => task.id))
          const fresh = data.items.filter((task) => !known.has(task.id))
          return {
            ...current,
            [status]: {
              items: page === 1 ? fresh : [...current[status].items, ...fresh],
              total: data.total,
              page: data.page,
              totalPages: data.total_pages,
              loading: false,
              error: null,
            },
          }
        })
      } catch (error) {
        if (id !== generation.current) return
        setColumns((current) => ({
          ...current,
          [status]: { ...current[status], loading: false, error },
        }))
      }
    },
    [signature],
  )

  useEffect(() => {
    const id = ++generation.current
    TASK_STATUSES.forEach((status) => loadColumn(status, 1, id))
  }, [loadColumn, reloadKey])

  const loadMore = useCallback(
    (status) => loadColumn(status, columns[status].page + 1, generation.current),
    [loadColumn, columns],
  )

  const reloadColumn = useCallback((status) => loadColumn(status, 1, generation.current), [loadColumn])

  /** Moves `task` to `status`. Resolves with the updated task, or rejects after restoring the board. */
  const moveTask = useCallback(async (task, status) => {
    const from = task.status
    if (from === status) return task
    let snapshot
    setColumns((current) => {
      snapshot = current
      return {
        ...current,
        [from]: {
          ...current[from],
          items: current[from].items.filter((item) => item.id !== task.id),
          total: Math.max(0, current[from].total - 1),
        },
        [status]: {
          ...current[status],
          items: [{ ...task, status }, ...current[status].items],
          total: current[status].total + 1,
        },
      }
    })
    try {
      const updated = await taskService.update(task.id, { status })
      setColumns((current) => ({
        ...current,
        [status]: {
          ...current[status],
          items: current[status].items.map((item) => (item.id === task.id ? { ...item, ...updated } : item)),
        },
      }))
      return updated
    } catch (error) {
      setColumns(snapshot)
      throw error
    }
  }, [])

  return { columns, loadMore, reloadColumn, moveTask }
}
