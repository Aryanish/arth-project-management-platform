import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

export const TASK_VIEWS = ['board', 'list', 'cards', 'calendar']
const KEY = 'arth_task_view'

function remembered() {
  const value = localStorage.getItem(KEY)
  return TASK_VIEWS.includes(value) ? value : 'board'
}

/** The selected task view lives in the URL (?view=) and is remembered between visits. */
export function useViewPreference() {
  const [params, setParams] = useSearchParams()
  const fromUrl = params.get('view')
  const view = TASK_VIEWS.includes(fromUrl) ? fromUrl : remembered()

  const setView = useCallback(
    (next) => {
      localStorage.setItem(KEY, next)
      setParams(
        (current) => {
          const updated = new URLSearchParams(current)
          updated.set('view', next)
          return updated
        },
        { replace: true },
      )
    },
    [setParams],
  )

  return [view, setView]
}
