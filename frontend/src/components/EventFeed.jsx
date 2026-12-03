import { useCallback, useEffect, useRef, useState } from 'react'
import { eventMarker, OUTCOME_STYLES } from '../utils/events'
import { formatDateTime, timeAgo } from '../utils/format'
import Button from './ui/Button'
import { EmptyState, ErrorAlert } from './ui/Feedback'
import { PageLoader } from './ui/Spinner'

const PAGE_SIZE = 15

function SecurityMeta({ event }) {
  return (
    <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
      <span
        className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${OUTCOME_STYLES[event.outcome]}`}
      >
        {event.outcome}
      </span>
      {event.ip_address && <span>IP {event.ip_address}</span>}
      {event.request_id && <span className="font-mono">req {event.request_id}</span>}
    </span>
  )
}

function EventRow({ event, showSecurityMeta }) {
  const marker = eventMarker(event)
  return (
    <li className="flex gap-3 px-4 py-3 sm:px-5">
      <span
        aria-hidden="true"
        className={`mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${marker.className}`}
      >
        {marker.glyph}
      </span>
      <div className="min-w-0 flex-1">
        <p className="break-words text-sm text-slate-800">{event.message}</p>
        <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
          <time dateTime={event.created_at} title={formatDateTime(event.created_at)}>
            {timeAgo(event.created_at)}
          </time>
          {showSecurityMeta && <SecurityMeta event={event} />}
        </div>
      </div>
    </li>
  )
}

/**
 * A paginated, "load more" list of events. `fetchPage({ page, limit })` must be a stable
 * function (wrap it in useCallback); bump `reloadKey` to fetch the first page again.
 */
export default function EventFeed({
  fetchPage,
  reloadKey = 0,
  showSecurityMeta = false,
  emptyTitle,
  emptyDescription,
}) {
  const [state, setState] = useState({
    items: [],
    page: 0,
    total: 0,
    totalPages: 0,
    loading: true,
    loadingMore: false,
    error: null,
  })
  const requestId = useRef(0)

  const load = useCallback(
    async (page) => {
      const id = ++requestId.current
      setState((current) =>
        page === 1
          ? { ...current, loading: true, error: null }
          : { ...current, loadingMore: true, error: null },
      )
      try {
        const data = await fetchPage({ page, limit: PAGE_SIZE })
        if (id !== requestId.current) return
        setState((current) => {
          const known = new Set(page === 1 ? [] : current.items.map((item) => item.id))
          const fresh = data.items.filter((item) => !known.has(item.id))
          return {
            items: page === 1 ? fresh : [...current.items, ...fresh],
            page: data.page,
            total: data.total,
            totalPages: data.total_pages,
            loading: false,
            loadingMore: false,
            error: null,
          }
        })
      } catch (error) {
        if (id !== requestId.current) return
        setState((current) => ({ ...current, loading: false, loadingMore: false, error }))
      }
    },
    [fetchPage],
  )

  useEffect(() => {
    load(1)
  }, [load, reloadKey])

  if (state.loading && state.items.length === 0) return <PageLoader label="Loading activity…" />

  if (state.error && state.items.length === 0) {
    return (
      <div className="p-4">
        <ErrorAlert error={state.error} onRetry={() => load(1)} />
      </div>
    )
  }

  if (state.items.length === 0) {
    return (
      <div className="p-4">
        <EmptyState icon="🕑" title={emptyTitle} description={emptyDescription} />
      </div>
    )
  }

  return (
    <div>
      <ol className="divide-y divide-slate-100" aria-label="Events">
        {state.items.map((event) => (
          <EventRow key={event.id} event={event} showSecurityMeta={showSecurityMeta} />
        ))}
      </ol>
      <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-sm text-slate-500 sm:px-5">
        <span>
          Showing {state.items.length} of {state.total}
        </span>
        {state.page < state.totalPages && (
          <Button variant="secondary" size="sm" loading={state.loadingMore} onClick={() => load(state.page + 1)}>
            Load more
          </Button>
        )}
      </div>
      {state.error && (
        <div className="px-4 pb-4 sm:px-5">
          <ErrorAlert error={state.error} />
        </div>
      )}
    </div>
  )
}
