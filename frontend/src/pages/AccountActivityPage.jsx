import { useCallback } from 'react'
import EventFeed from '../components/EventFeed'
import { Card, PageHeader } from '../components/ui/Layout'
import { activityService } from '../services/projectService'

export default function AccountActivityPage() {
  const fetchPage = useCallback((params) => activityService.mySecurityEvents(params), [])

  return (
    <>
      <PageHeader
        title="Account activity"
        description="Sign-ins, failed attempts, session renewals and denied actions on your account. If something here looks unfamiliar, sign out and change your password."
      />
      <Card>
        <EventFeed
          fetchPage={fetchPage}
          showSecurityMeta
          emptyTitle="Nothing recorded yet"
          emptyDescription="Security events for your account will appear here."
        />
      </Card>
    </>
  )
}
