import { useState } from 'react'
import {
  createUpload,
  getResults,
  resultsCsvUrl,
  type RuleSummary,
  type Upload,
} from './api'
import { FilePicker } from './FilePicker'
import { QuestionBox } from './QuestionBox'
import { ReportPanel } from './ReportPanel'
import { RuleResults } from './RuleResults'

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
      setChecked({ upload, rules: await getResults(upload.upload_id) })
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
        <div key={checked.upload.upload_id}>
          <div className="summary">
            <p>
              <strong data-testid="file-name">{checked.upload.file_name}</strong>
              {' · '}
              {checked.upload.row_count === null
                ? 'row count unknown: the file could not be read'
                : `${checked.upload.row_count} rows`}
            </p>
            <a className="button secondary" href={resultsCsvUrl(checked.upload.upload_id)} download>
              Export CSV
            </a>
          </div>
          <ReportPanel uploadId={checked.upload.upload_id} />
          <RuleResults uploadId={checked.upload.upload_id} rules={checked.rules} />
          <QuestionBox uploadId={checked.upload.upload_id} />
        </div>
      )}
    </main>
  )
}
