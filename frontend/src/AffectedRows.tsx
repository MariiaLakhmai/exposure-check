import { useEffect, useState } from 'react'
import { getAffectedRows, type AffectedRow, type RuleSummary } from './api'
import { ResultBadge } from './ResultBadge'

// The value exactly as it is in the file. Spaces are kept so they can be seen.
function Value({ line }: { line: AffectedRow }) {
  if (line.value !== '') return <code className="value">{line.value}</code>
  if (line.result === 'Failed' && line.row !== null) return <span className="empty">(empty)</span>
  return <>—</>
}

export function AffectedRows({ oedSetId, rule }: { oedSetId: number; rule: RuleSummary }) {
  const ruleId = rule.rule_id
  const [lines, setLines] = useState<AffectedRow[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getAffectedRows(oedSetId, ruleId).then(setLines, (e: Error) => setError(e.message))
  }, [oedSetId, ruleId])

  if (error) return <p className="error">{error}</p>
  if (!lines) return <p>Loading…</p>
  if (lines.length === 0) return <p>No affected rows.</p>

  return (
    <table aria-label={`Affected rows for ${ruleId}`}>
      <thead>
        <tr>
          <th>Rule</th>
          <th>Row</th>
          <th>Field</th>
          <th>Value</th>
          <th>Result</th>
          <th>Message</th>
        </tr>
      </thead>
      <tbody>
        {lines.map((line, index) => (
          <tr key={index} data-testid="affected-row">
            <td>
              {rule.rule_id} {rule.rule_name}
            </td>
            <td>{line.row ?? (line.line === null ? '—' : `Line ${line.line}`)}</td>
            <td>{line.field || '—'}</td>
            <td>
              <Value line={line} />
            </td>
            <td>
              <ResultBadge result={line.result} />
            </td>
            <td>{line.message}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
