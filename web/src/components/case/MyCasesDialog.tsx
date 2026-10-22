import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCaseStore } from '../../state/caseStore.ts'
import { ApiError, createCase, deleteCase, listCases, updateCase } from '../../lib/casesApi.ts'
import type { NewCustomCase } from '../../lib/casesApi.ts'
import type { CustomCase } from '../../lib/caseSchema.ts'

type MyCasesDialogProps = { onClose: () => void }

type FormState = { id: string | null; version: number | null; name: string; basis: 'inside' | 'outside'; length: string; width: string; height: string }

/** The case-spec fields (style/board/allowances/blank/dividers/rounding) not exposed in the
 * add/edit form: inherited from the current Case Designer spec, mirroring `CandidateTable`'s
 * "Save this case" default (W5). Edits to these happen via "Save this case" on a candidate,
 * not here — the brief scopes this dialog to list/add/edit/delete of name/basis/dims. */
function caseFieldsFromCurrentSpec() {
  const caseSpec = useCaseStore.getState().inputs.case
  return {
    style: caseSpec.style,
    board: caseSpec.board,
    allowances: caseSpec.allowances,
    blank: caseSpec.blank,
    dividers: caseSpec.dividers,
    rounding_mm: caseSpec.rounding_mm,
  }
}

function blankForm(): FormState {
  return { id: null, version: null, name: '', basis: 'inside', length: '', width: '', height: '' }
}

function formFor(c: CustomCase): FormState {
  return {
    id: c.id,
    version: c.version,
    name: c.name,
    basis: c.basis,
    length: String(c.dims_mm.length),
    width: String(c.dims_mm.width),
    height: String(c.dims_mm.height),
  }
}

function buildNewCustomCase(form: FormState): NewCustomCase {
  return {
    name: form.name.trim(),
    basis: form.basis,
    dims_mm: { length: Number(form.length), width: Number(form.width), height: Number(form.height) },
    ...caseFieldsFromCurrentSpec(),
  }
}

/**
 * "My cases" management dialog (task W7, §8): list, add, edit and delete saved cases via
 * `casesApi.ts` (Wave B ruling). Optimistic concurrency: an edit's 409 shows "This case
 * changed elsewhere; reloaded" and refreshes the list (the stale local edit is dropped).
 * Focus trap and focus-on-open/restore-on-close mirror slice 1's `ProjectsDialog`.
 */
export function MyCasesDialog({ onClose }: MyCasesDialogProps) {
  const queryClient = useQueryClient()
  const { data: cases, error: listError } = useQuery<CustomCase[]>({ queryKey: ['cases'], queryFn: listCases })
  const [form, setForm] = useState<FormState | null>(null)
  const [conflictMsg, setConflictMsg] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDivElement>(null)

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['cases'] })

  const createMutation = useMutation({
    mutationFn: createCase,
    onSuccess: () => {
      invalidate()
      setForm(null)
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, version, ...rest }: NewCustomCase & { id: string; version: number }) => updateCase(id, { ...rest, version }),
    onSuccess: () => {
      invalidate()
      setForm(null)
      setConflictMsg(null)
    },
    onError: (e: unknown) => {
      if (e instanceof ApiError && e.status === 409) {
        setConflictMsg('This case changed elsewhere; reloaded')
        invalidate()
        setForm(null)
        return
      }
      throw e
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteCase(id),
    onSuccess: invalidate,
  })

  useEffect(() => {
    dialogRef.current?.focus()
  }, [])

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        onClose()
        return
      }
      if (e.key !== 'Tab') return
      const dialog = dialogRef.current
      if (!dialog) return
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'),
      ).filter((el) => !el.hasAttribute('disabled'))
      if (focusable.length === 0) return
      const first = focusable[0]!
      const last = focusable[focusable.length - 1]!
      if (e.shiftKey) {
        if (document.activeElement === first || !dialog.contains(document.activeElement)) {
          e.preventDefault()
          last.focus()
        }
      } else {
        if (document.activeElement === last || !dialog.contains(document.activeElement)) {
          e.preventDefault()
          first.focus()
        }
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  function startAdd() {
    setConflictMsg(null)
    setForm(blankForm())
  }

  function startEdit(c: CustomCase) {
    setConflictMsg(null)
    setForm(formFor(c))
  }

  function cancelForm() {
    setForm(null)
  }

  function submitForm() {
    if (!form) return
    const body = buildNewCustomCase(form)
    if (form.id === null) {
      createMutation.mutate(body)
    } else {
      updateMutation.mutate({ ...body, id: form.id, version: form.version! })
    }
  }

  function updateField<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((prev) => (prev ? { ...prev, [key]: value } : prev))
  }

  return (
    <div className="dialog-backdrop">
      <div role="dialog" aria-modal="true" aria-label="My cases" ref={dialogRef} tabIndex={-1} className="my-cases-dialog">
        <div className="my-cases-dialog-header">
          <h2>My cases</h2>
          <button type="button" aria-label="Close" onClick={onClose}>
            ×
          </button>
        </div>
        {listError && <p role="alert">{listError instanceof Error ? listError.message : 'Failed to load cases'}</p>}
        {conflictMsg && <p role="alert">{conflictMsg}</p>}

        {!form && (
          <>
            {cases && cases.length === 0 && <p>You haven&apos;t saved any cases yet.</p>}
            {cases && cases.length > 0 && (
              <ul>
                {cases.map((c) => (
                  <li key={c.id}>
                    <span>
                      {c.name} ({c.basis})
                    </span>
                    <button type="button" onClick={() => startEdit(c)}>
                      Edit
                    </button>
                    <button type="button" onClick={() => deleteMutation.mutate(c.id)}>
                      Delete
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <button type="button" onClick={startAdd}>
              Add case
            </button>
          </>
        )}

        {form && (
          <div className="field-group">
            <div className="field">
              <label htmlFor="my-case-name">Name</label>
              <input id="my-case-name" type="text" value={form.name} onChange={(e: ChangeEvent<HTMLInputElement>) => updateField('name', e.target.value)} />
            </div>
            <div className="unit-toggle" role="group" aria-label="Basis">
              <button type="button" aria-pressed={form.basis === 'inside'} onClick={() => updateField('basis', 'inside')}>
                Inside
              </button>
              <button type="button" aria-pressed={form.basis === 'outside'} onClick={() => updateField('basis', 'outside')}>
                Outside
              </button>
            </div>
            <div className="field">
              <label htmlFor="my-case-length">Length (mm)</label>
              <input id="my-case-length" type="text" inputMode="decimal" value={form.length} onChange={(e: ChangeEvent<HTMLInputElement>) => updateField('length', e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="my-case-width">Width (mm)</label>
              <input id="my-case-width" type="text" inputMode="decimal" value={form.width} onChange={(e: ChangeEvent<HTMLInputElement>) => updateField('width', e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="my-case-height">Height (mm)</label>
              <input id="my-case-height" type="text" inputMode="decimal" value={form.height} onChange={(e: ChangeEvent<HTMLInputElement>) => updateField('height', e.target.value)} />
            </div>
            <button type="button" onClick={submitForm}>
              Save case
            </button>
            <button type="button" onClick={cancelForm}>
              Cancel
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
