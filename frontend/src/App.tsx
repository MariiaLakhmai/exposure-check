import { useCallback, useRef, useState } from 'react'
import {
  createUpload,
  getResults,
  type RuleSummary,
  type SavedFile,
  type SavedSet,
  type Upload,
} from './api'
import { FilePicker } from './FilePicker'
import { QuestionBox } from './QuestionBox'
import { ReportPanel } from './ReportPanel'
import { formatUploadTime, SavedChecks } from './SavedChecks'
import { RuleResults } from './RuleResults'
import { WarningBanner } from './WarningBanner'

interface Checked {
  upload: Upload
  rules: RuleSummary[]
  savedAt: string | null // set when this is a saved check being shown again, not a new upload
}

export function App() {
  const [checked, setChecked] = useState<Checked | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)

  const closeMenu = useCallback(() => {
    setMenuOpen(false)
    menuButton.current?.focus()
  }, [])

  // Show a saved check. The results and report are read as they were saved:
  // nothing is run again and the agent is not called.
  async function showSaved(set: SavedSet, file: SavedFile) {
    closeMenu()
    if (checked?.upload.oed_set_id === set.oed_set_id) return // already on screen
    setError('')
    try {
      const rules = await getResults(set.oed_set_id)
      setChecked({
        upload: { oed_set_id: set.oed_set_id, file_name: file.file_name, row_count: file.row_count },
        rules,
        savedAt: set.uploaded_at,
      })
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function check(source: Parameters<typeof createUpload>[0]) {
    setBusy(true)
    setError('')
    setChecked(null)
    try {
      const upload = await createUpload(source)
      setChecked({ upload, rules: await getResults(upload.oed_set_id), savedAt: null })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main>
      <div className="top">
        <button
          type="button"
          className="menu-button"
          ref={menuButton}
          aria-label="Open saved checks"
          aria-expanded={menuOpen}
          aria-controls="saved-checks"
          onClick={() => setMenuOpen(true)}
        >
          <span aria-hidden="true">☰</span>
        </button>
        <h1>Exposure Check</h1>
      </div>
      <p className="intro">Checks an OED Location file and shows what is wrong, where.</p>
      <FilePicker
        busy={busy}
        onSample={(sample) => check({ sample })}
        onFile={(file) => check({ file })}
      />
      {menuOpen && (
        <SavedChecks
          currentOedSetId={checked?.upload.oed_set_id ?? null}
          onChoose={showSaved}
          onClose={closeMenu}
        />
      )}
      {busy && <p role="status">Running the checks…</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {checked && (
        // The key starts everything below afresh for each new upload.
        <div key={checked.upload.oed_set_id}>
          {checked.savedAt && (
            <p className="viewing" role="note">
              Showing the saved check from <strong>{formatUploadTime(checked.savedAt)}</strong>. It
              was not run again.
            </p>
          )}
          <WarningBanner rules={checked.rules} />
          <div className="columns">
            <div>
              <RuleResults upload={checked.upload} rules={checked.rules} />
            </div>
            <div>
              <ReportPanel oedSetId={checked.upload.oed_set_id} />
              {!checked.savedAt && <QuestionBox oedSetId={checked.upload.oed_set_id} />}
            </div>
          </div>
        </div>
      )}
    </main>
  )
}
