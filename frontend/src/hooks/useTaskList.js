import { useCallback, useState } from 'react'
import { DEFAULT_PAGE_SIZE } from '../utils/constants'
import { useAsync } from './useAsync'

/**
 * A paginated task list for the List and Cards views. `fetchPage(params)` returns the
 * paginated payload; the page resets to 1 whenever `query` or `extraDeps` change, and
 * bumping `reloadKey` fetches again.
 */
export function useTaskList(fetchPage, query, extraDeps = [], reloadKey = 0) {
  const signature = JSON.stringify([query, extraDeps])
  const [pageState, setPageState] = useState({ page: 1, signature })

  let page = pageState.page
  if (pageState.signature !== signature) {
    page = 1
    setPageState({ page: 1, signature })
  }

  const setPage = useCallback((next) => setPageState((current) => ({ ...current, page: next })), [])

  const result = useAsync(
    () => fetchPage({ ...query, page, limit: DEFAULT_PAGE_SIZE }),
    [signature, page, reloadKey],
  )

  return { ...result, page, setPage }
}
