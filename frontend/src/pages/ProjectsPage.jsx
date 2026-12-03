import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import ProjectCard from '../components/ProjectCard'
import ProjectFormModal from '../components/ProjectFormModal'
import Button from '../components/ui/Button'
import { EmptyState, ErrorAlert } from '../components/ui/Feedback'
import { PageHeader } from '../components/ui/Layout'
import { Skeleton } from '../components/ui/Skeleton'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../hooks/useToast'
import { projectService } from '../services/projectService'

export default function ProjectsPage() {
  const toast = useToast()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const [creating, setCreating] = useState(searchParams.get('new') === '1')
  const { data: projects, loading, error, reload } = useAsync(() => projectService.list(), [])

  const closeCreate = () => {
    setCreating(false)
    if (searchParams.has('new')) setSearchParams({}, { replace: true })
  }

  const handleCreate = async (payload) => {
    const project = await projectService.create(payload)
    toast.success(`Project "${project.name}" created`)
    navigate(`/projects/${project.id}`)
  }

  return (
    <>
      <PageHeader
        title="Projects"
        description="Projects you own or have been added to."
        actions={<Button onClick={() => setCreating(true)}>+ New project</Button>}
      />

      {loading && !projects && (
        <div role="status" aria-label="Loading projects" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }, (_, index) => (
            <Skeleton key={index} className="h-44 rounded-2xl" />
          ))}
        </div>
      )}
      {error && <ErrorAlert error={error} onRetry={reload} />}

      {projects && projects.length === 0 && (
        <EmptyState
          icon="📁"
          title="No projects yet"
          description="Create your first project to start organising tasks, or ask a teammate to add you."
          action={<Button onClick={() => setCreating(true)}>Create project</Button>}
        />
      )}

      {projects && projects.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </div>
      )}

      <ProjectFormModal open={creating} onClose={closeCreate} onSubmit={handleCreate} />
    </>
  )
}
