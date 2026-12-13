import { useEffect, useRef, useState } from 'react'
import { getHistory, type HistoryFile, type HistorySet } from './api'

const DATE = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'UTC',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

/** The time as saved, in UTC, e.g. "13 Dec 2026, 22:36 UTC". It is not converted. */
export const formatUploadTime = (iso: string) => `${DATE.format(new Date(iso))} UTC`

export const rowsText = (rowCount: number | null) =>
  rowCount === null
    ? 'row count unknown: the file could not be read'
    : `${rowCount} ${rowCount === 1 ? 'row' : 'rows'}`

interface Props {
  currentOedSetId: number | null // the set now on screen, marked in the list
  onChoose: (set: HistorySet, file: HistoryFile) => void
  onClose: () => void
}

/** The Checks & Reports History panel. It is only on the page while it is open. */
export function ChecksHistory({ currentOedSetId, onChoose, onClose }: Props) {
  const [sets, setSets] = useState<HistorySet[] | null>(null) // null: not heard back yet
  const [error, setError] = useState('')
  const panel = useRef<HTMLDivElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)

  // Fetched each time the panel opens, so a report that has just become ready is included.
  useEffect(() => {
    getHistory().then(setSets, (e: Error) => setError(e.message))
  }, [])

  useEffect(() => {
    closeButton.current?.focus()
  }, [])

  // Esc closes. Tab stays inside the panel while it is open.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') return onClose()
      if (event.key !== 'Tab') return
      const items = panel.current?.querySelectorAll<HTMLElement>('button:not(:disabled)')
      if (!items?.length) return
      const first = items[0]
      const last = items[items.length - 1]
      if (!panel.current?.contains(document.activeElement)) {
        event.preventDefault()
        first.focus()
      } else if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <>
      <div className="scrim" onClick={onClose} aria-hidden="true" />
      <div
        className="sidebar"
        id="checks-history"
        role="dialog"
        aria-modal="true"
        aria-labelledby="checks-history-title"
        ref={panel}
      >
        <div className="sidebar-head">
          <h2 id="checks-history-title">Checks &amp; Reports History</h2>
          <button type="button" className="close-button" ref={closeButton} onClick={onClose}>
            Close
          </button>
        </div>
        {error ? (
          <p className="error" role="alert">
            {error}
          </p>
        ) : sets === null ? (
          <p role="status">Loading the history…</p>
        ) : sets.length === 0 ? (
          <p className="intro">Nothing in the history yet.</p>
        ) : (
          <ul className="saved">
            {sets.map((set) => (
              <li key={set.oed_set_id}>
                <time dateTime={set.uploaded_at}>{formatUploadTime(set.uploaded_at)}</time>
                <ul className="saved-files">
                  {set.files.map((file) => (
                    <li key={file.oed_file_id}>
                      <button
                        type="button"
                        className="saved-file"
                        aria-current={set.oed_set_id === currentOedSetId ? 'true' : undefined}
                        onClick={() => onChoose(set, file)}
                      >
                        <span className="kind">{file.file_type}</span>
                        <span className="name">{file.file_name}</span>
                        <span className="rows">{rowsText(file.row_count)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}
