import { useCallback, useMemo, useState } from 'react'
import { useDebounce } from './useDebounce'

const INITIAL_FILTERS = { search: '', status: '', priority: '' }

/**
 * Search (debounced), status and priority filters shared by every task view.
 * `query` holds the values to send to the API.
 */
export function useTaskFilters() {
  const [filters, setFilters] = useState(INITIAL_FILTERS)
  const search = useDebounce(filters.search)

  const updateFilter = useCallback((name, value) => {
    setFilters((current) => ({ ...current, [name]: value }))
  }, [])
  const resetFilters = useCallback(() => setFilters(INITIAL_FILTERS), [])

  const query = useMemo(
    () => ({ search, status: filters.status, priority: filters.priority }),
    [search, filters.status, filters.priority],
  )
  const hasActiveFilters = Boolean(filters.search || filters.status || filters.priority)

  return { filters, query, updateFilter, resetFilters, hasActiveFilters }
}
