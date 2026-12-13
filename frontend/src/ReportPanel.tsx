import { useEffect, useState } from 'react'
import { getReport, retryReport, type Report } from './api'
import { FormatWarning } from './FormatWarning'
import { ModelName } from './ModelName'
import { NumberWarning } from './NumberWarning'
import { parseReport } from './parseReport'
import { ReportView } from './ReportView'

const CHECK_AGAIN_AFTER_MS = 1000

const failed = (reason: string): Report => ({ status: 'failed', report: '', reason })

export function ReportPanel({ oedSetId }: { oedSetId: number }) {
  const [report, setReport] = useState<Report | null>(null) // null: not heard back yet
  const [retrying, setRetrying] = useState(false)

  // Ask for the report until it is no longer pending.
  const waiting = report === null || report.status === 'pending'
  useEffect(() => {
    if (!waiting) return
    let stopped = false
    let timer: number
    async function ask() {
      const answer = await getReport(oedSetId).catch((e: Error) => failed(e.message))
      if (stopped) return
      setReport(answer)
      if (answer.status === 'pending') timer = window.setTimeout(ask, CHECK_AGAIN_AFTER_MS)
    }
    ask()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [oedSetId, waiting])

  async function tryAgain() {
    setRetrying(true)
    try {
      // The report may be fine and only fetching it went wrong, so look first.
      const current = await getReport(oedSetId)
      setReport(current.status === 'failed' ? await retryReport(oedSetId) : current)
    } catch (e) {
      setReport(failed((e as Error).message))
    } finally {
      setRetrying(false)
    }
  }

  // The laid-out view is used only for a report with no format problems that parses exactly.
  const parsed =
    report && report.status === 'ready' && !report.format_problems?.length
      ? parseReport(report.report)
      : null

  return (
    <section className="card" aria-label="AI report">
      <h2>AI report</h2>
      {retrying || waiting ? (
        <p role="status">Writing the report…</p>
      ) : report.status === 'failed' ? (
        <div role="alert">
          <p className="error">
            <strong>The report could not be generated</strong>
          </p>
          <p>{report.reason}</p>
          <button type="button" onClick={tryAgain}>
            Try again
          </button>
        </div>
      ) : (
        <>
          <NumberWarning numbers={report.unverified_numbers} />
          <FormatWarning problems={report.format_problems} />
          {parsed ? (
            <ReportView parsed={parsed} />
          ) : (
            <p className="report-text">{report.report}</p>
          )}
          <ModelName model={report.model} />
        </>
      )}
    </section>
  )
}
