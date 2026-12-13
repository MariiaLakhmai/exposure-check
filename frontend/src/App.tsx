import { useState } from 'react'
import { createUpload, getResults, type RuleSummary, type Upload } from './api'
import { FilePicker } from './FilePicker'
import { QuestionBox } from './QuestionBox'
import { ReportPanel } from './ReportPanel'
import { RuleResults } from './RuleResults'
import { WarningBanner } from './WarningBanner'

interface Checked {
  upload: Upload
  rules: RuleSummary[]
}

export function App() {
  const [checked, setChecked] = useState<Checked | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function check(source: Parameters<typeof createUpload>[0]) {
    setBusy(true)
    setError('')
    setChecked(null)
    try {
      const upload = await createUpload(source)
      setChecked({ upload, rules: await getResults(upload.oed_set_id) })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main>
      <h1>Exposure Check</h1>
      <p className="intro">Checks an OED Location file and shows what is wrong, where.</p>
      <FilePicker
        busy={busy}
        onSample={(sample) => check({ sample })}
        onFile={(file) => check({ file })}
      />
      {busy && <p role="status">Running the checks…</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {checked && (
        // The key starts everything below afresh for each new upload.
        <div key={checked.upload.oed_set_id}>
          <WarningBanner rules={checked.rules} />
          <div className="columns">
            <div>
              <RuleResults upload={checked.upload} rules={checked.rules} />
            </div>
            <div>
              <ReportPanel oedSetId={checked.upload.oed_set_id} />
              <QuestionBox oedSetId={checked.upload.oed_set_id} />
            </div>
          </div>
        </div>
      )}
    </main>
  )
}
