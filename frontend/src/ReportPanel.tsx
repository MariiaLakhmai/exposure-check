import type { Report, RuleSummary } from './api'
import { FormatWarning } from './FormatWarning'
import { ModelName } from './ModelName'
import { NumberWarning } from './NumberWarning'
import type { ParsedReport } from './parseReport'
import { ReportView } from './ReportView'

interface Props {
  report: Report | null
  parsed: ParsedReport | null // null when the report cannot be laid out
  writing: boolean
  tryAgain: () => void
  rules: RuleSummary[]
  onOpenRule: (ruleId: string) => void
}

export function ReportPanel({ report, parsed, writing, tryAgain, rules, onOpenRule }: Props) {
  return (
    <section className="card report-card" aria-label="AI report">
      <h2>AI report</h2>
      {writing || !report ? (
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
            <ReportView parsed={parsed} rules={rules} onOpenRule={onOpenRule} />
          ) : (
            <p className="report-text">{report.report}</p>
          )}
          <ModelName model={report.model} />
        </>
      )}
    </section>
  )
}
