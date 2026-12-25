import { useEffect, useState } from 'react'
import { getAffectedRows, type AffectedRow } from './api'
import { shortOutcome } from './ResultBadge'
import { blockedBy } from './blocked'

// The value exactly as it is in the file. Spaces are kept so they can be seen.
function Value({ line }: { line: AffectedRow }) {
  if (line.value !== '') return <code className="value">{line.value}</code>
  if (line.result === 'Failed' && line.row !== null) return <span className="empty">(empty)</span>
  return <>—</>
}

/** Failed rows first, then the rows that could not run, each in row order. Only the order changes. */
function inReadingOrder(rows: AffectedRow[]): AffectedRow[] {
  const rank = (r: AffectedRow) => (r.result === 'Failed' ? 0 : 1)
  const place = (r: AffectedRow) => r.row ?? r.line ?? 0
  return [...rows].sort((a, b) => rank(a) - rank(b) || place(a) - place(b))
}

/** The rows one rule failed, or could not run on, as a table. */
export function AffectedRows({ oedSetId, ruleId }: { oedSetId: number; ruleId: string }) {
  const [lines, setLines] = useState<AffectedRow[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    getAffectedRows(oedSetId, ruleId).then(
      (rows) => setLines(inReadingOrder(rows)),
      (e: Error) => setError(e.message),
    )
  }, [oedSetId, ruleId])

  if (error) return <p className="error">{error}</p>
  if (!lines) return <p>Loading…</p>
  if (lines.length === 0) return <p className="none">No affected rows.</p>

  return (
    // Focusable so that a keyboard user can scroll a wide table sideways.
    <div className="table-scroll" tabIndex={0}>
      <table aria-label={`Affected rows for ${ruleId}`}>
        <thead>
          <tr>
            <th scope="col">Row number</th>
            <th scope="col">Field name</th>
            <th scope="col">Value in file</th>
            <th scope="col">Result</th>
            <th scope="col">Message</th>
          </tr>
        </thead>
        <tbody>
          {lines.map((line, index) => (
            <tr key={index} data-testid="affected-row">
              <td data-label="Row number">{line.row ?? (line.line === null ? '—' : `Line ${line.line}`)}</td>
              <td className="field-name" data-label="Field name">
                {line.field || '—'}
              </td>
              <td data-label="Value in file">
                <Value line={line} />
              </td>
              <td
                className={`result-text ${line.result.toLowerCase().replace(' ', '-')}`}
                data-label="Result"
              >
                {shortOutcome(line.result)}
              </td>
              <td data-label="Message">{line.result === 'Not run' ? blockedBy(line.message) : line.message}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
