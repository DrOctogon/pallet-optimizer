import { useEffect, useRef, useState } from 'react'
import { listProjects } from '../lib/api.ts'
import type { ProjectSummary } from '../lib/api.ts'

type ProjectsDialogProps = {
  onClose: () => void
  onOpenProject: (id: string) => void
}

/**
 * Open-project dialog (§8): fetches `listProjects()` on mount, shows newest first, and
 * loads the clicked project via the parent's `onOpenProject`. A `role="dialog"` div
 * (not native `<dialog>`, which jsdom doesn't implement `showModal` for) with
 * `aria-modal`, focus-on-open and Escape-to-close.
 */
export function ProjectsDialog({ onClose, onOpenProject }: ProjectsDialogProps) {
  const [projects, setProjects] = useState<ProjectSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    listProjects()
      .then((list) => {
        if (!cancelled) setProjects(list)
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Failed to load projects')
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    dialogRef.current?.focus()
  }, [])

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  const sorted = projects ? [...projects].sort((a, b) => b.updated_at.localeCompare(a.updated_at)) : null

  return (
    <div role="dialog" aria-modal="true" aria-label="Open project" ref={dialogRef} tabIndex={-1} className="projects-dialog">
      <div className="projects-dialog-header">
        <h2>Open project</h2>
        <button type="button" aria-label="Close" onClick={onClose}>
          ×
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {!error && sorted === null && <p>Loading…</p>}
      {sorted && sorted.length === 0 && <p>No projects yet.</p>}
      {sorted && sorted.length > 0 && (
        <ul>
          {sorted.map((p) => (
            <li key={p.id}>
              <button type="button" onClick={() => onOpenProject(p.id)}>
                {p.name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
