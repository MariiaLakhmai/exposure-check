import type { ParsedReport, Seg } from './parseReport'

// Everything below is drawn as plain text by React, never as HTML, so nothing in the report
// (the AI's words or values from the file) can add markup to the page.

function Highlighted({ segs }: { segs: Seg[] }) {
  return (
    <>
      {segs.map((s, i) =>
        s.kind === 'text' ? (
          s.text
        ) : (
          <span key={i} className={`hl-${s.kind}`}>
            {s.text}
          </span>
        ),
      )}
    </>
  )
}

/** The report laid out for scanning. */
export function ReportView({ parsed }: { parsed: ParsedReport }) {
  const className = (answer: string) => answer.toLowerCase().replace(' ', '-')
  return (
    <div className="report-view">
      {parsed.banner && <p className="mock-banner">{parsed.banner}</p>}
      <h3>Top issues</h3>
      {parsed.issues.length === 0 && <p>None</p>}
      {parsed.issues.map((issue, n) => (
        <article className="issue" key={n} data-testid="issue">
          <div className="issue-head">
            <h4>{issue.rule}</h4>
            <span className={`badge ${className(issue.severity)}`}>{issue.severity}</span>
          </div>
          <dl>
            <div className="part">
              <dt>What</dt>
              <dd>
                <Highlighted segs={issue.what} />
              </dd>
            </div>
            {issue.parts.map((part) => (
              <div className="part" key={part.label}>
                <dt>{part.label}</dt>
                <dd>
                  {part.fixed}
                  <div className="insight">
                    <span className="insight-label">{part.insightLabel}</span>
                    {part.insight}
                  </div>
                </dd>
              </div>
            ))}
          </dl>
        </article>
      ))}
      {parsed.notShown && <p>{parsed.notShown}</p>}

      <h3>Patterns</h3>
      {parsed.patterns.length === 0 ? (
        <p>None</p>
      ) : (
        <ul className="patterns">
          {parsed.patterns.map((p, i) => (
            <li key={i}>
              <Highlighted segs={p} />
            </li>
          ))}
        </ul>
      )}

      <h3>Verdict</h3>
      <div className="verdict">
        <p className="verdict-question">Can this file be used for modelling?</p>
        <span className={`verdict-answer ${className(parsed.answer)}`} data-testid="verdict-answer">
          {parsed.answer}
        </span>
        {parsed.answerNote && <p>{parsed.answerNote}</p>}
        <p>
          <Highlighted segs={parsed.blocker} />
        </p>
        <p>
          <Highlighted segs={parsed.notRun} />
        </p>
      </div>
    </div>
  )
}
