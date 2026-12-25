import { useCallback, useMemo, useRef, useState } from 'react'
import {
  createUpload,
  getResults,
  type RuleSummary,
  type HistoryFile,
  type HistorySet,
  type Upload,
} from './api'
import { FilePicker } from './FilePicker'
import { QuestionBox } from './QuestionBox'
import { ReportPanel } from './ReportPanel'
import { ChecksHistory, formatUploadTime } from './ChecksHistory'
import { parseReport } from './parseReport'
import { RuleResults, type Insights } from './RuleResults'
import { useReport } from './useReport'
import { WarningBanner } from './WarningBanner'

interface Checked {
  upload: Upload
  rules: RuleSummary[]
  historyAt: string | null // set when an entry from the history is shown again, not a new upload
}

/** The two columns. The rule that is open is shared, so the report can open it too, and the
 *  report is read once, for both the AI insights on the left and the summary on the right. */
function Columns({ checked }: { checked: Checked }) {
  const [openRule, setOpenRule] = useState('')
  const [reveal, setReveal] = useState(0) // changes each time the report opens a rule
  const { report, writing, tryAgain } = useReport(checked.upload.oed_set_id)
  const toggle = (ruleId: string) => setOpenRule(openRule === ruleId ? '' : ruleId)
  const openFromReport = (ruleId: string) => {
    setOpenRule(ruleId)
    setReveal((n) => n + 1)
  }

  // The laid-out view is used only for a report with no format problems that parses exactly.
  const parsed = useMemo(
    () =>
      report && report.status === 'ready' && !report.format_problems?.length
        ? parseReport(report.report)
        : null,
    [report],
  )
  // The AI's insights for the rules in the report's top issues. While the report is being
  // written the screen says so; if it cannot be laid out or has failed, only the fixed wording shows.
  const insights: Insights = writing ? 'writing' : parsed ? parsed.issues : 'none'

  return (
    <div className="columns">
      <div className="left">
        <RuleResults
          upload={checked.upload}
          rules={checked.rules}
          open={openRule}
          reveal={reveal}
          onToggle={toggle}
          insights={insights}
        />
      </div>
      <div className="right">
        <ReportPanel
          report={report}
          parsed={parsed}
          writing={writing}
          tryAgain={tryAgain}
          rules={checked.rules}
          onOpenRule={openFromReport}
        />
        {!checked.historyAt && <QuestionBox oedSetId={checked.upload.oed_set_id} />}
      </div>
    </div>
  )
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

  // Show an entry from the history. The results and report are read as they were saved:
  // nothing is run again and the agent is not called.
  async function showFromHistory(set: HistorySet, file: HistoryFile) {
    closeMenu()
    if (checked?.upload.oed_set_id === set.oed_set_id) return // already on screen
    setError('')
    try {
      const rules = await getResults(set.oed_set_id)
      setChecked({
        upload: { oed_set_id: set.oed_set_id, file_name: file.file_name, row_count: file.row_count },
        rules,
        historyAt: set.uploaded_at,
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
      setChecked({ upload, rules: await getResults(upload.oed_set_id), historyAt: null })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <header className="app-header">
        <button
          type="button"
          className="menu-button"
          ref={menuButton}
          aria-label="Open Checks &amp; Reports History"
          aria-expanded={menuOpen}
          aria-controls="checks-history"
          onClick={() => setMenuOpen(true)}
        >
          <svg aria-hidden="true" width="18" height="14" viewBox="0 0 18 14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <path d="M1 1h16M1 7h16M1 13h16" />
          </svg>
        </button>
        <h1>Exposure Check</h1>
        <div className="spacer" />
        <FilePicker
          busy={busy}
          onSample={(sample) => check({ sample })}
          onFile={(file) => check({ file })}
        />
      </header>
      <main>
        {menuOpen && (
          <ChecksHistory
            currentOedSetId={checked?.upload.oed_set_id ?? null}
            onChoose={showFromHistory}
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
            {checked.historyAt && (
              <p className="viewing" role="note">
                Showing the history entry from{' '}
                <strong>{formatUploadTime(checked.historyAt)}</strong>. It was not run again.
              </p>
            )}
            <WarningBanner rules={checked.rules} />
            <Columns checked={checked} />
          </div>
        )}
      </main>
    </>
  )
}
