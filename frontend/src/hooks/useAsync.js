import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Runs `asyncFn` whenever `deps` change and exposes `{ data, loading, error, reload }`.
 * Responses from stale requests are ignored so fast filter changes cannot race.
 */
export function useAsync(asyncFn, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: null })
  const requestId = useRef(0)

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(asyncFn, deps)

  const load = useCallback(async () => {
    const id = ++requestId.current
    setState((current) => ({ ...current, loading: true, error: null }))
    try {
      const data = await run()
      if (id === requestId.current) setState({ data, loading: false, error: null })
    } catch (error) {
      if (id === requestId.current) setState((current) => ({ ...current, loading: false, error }))
    }
  }, [run])

  useEffect(() => {
    load()
  }, [load])

  const setData = useCallback(
    (updater) =>
      setState((current) => ({
        ...current,
        data: typeof updater === 'function' ? updater(current.data) : updater,
      })),
    [],
  )

  return { ...state, reload: load, setData }
}
