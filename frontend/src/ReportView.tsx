import type { RuleSummary } from './api'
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
          <span key={i} className="hl-field">
            {s.text}
          </span>
        ),
      )}
    </>
  )
}

interface Props {
  parsed: ParsedReport
  rules: RuleSummary[]
  onOpenRule: (ruleId: string) => void
}

/** The report for the whole file: the verdict, the AI's summary, and the patterns. */
export function ReportView({ parsed, rules, onOpenRule }: Props) {
  const className = (answer: string) => answer.toLowerCase().replace(' ', '-')
  const label = (id: string) => {
    const rule = rules.find((r) => r.rule_id === id)
    return rule ? `${id} ${rule.rule_name}` : id
  }
  return (
    <div className="report-view">
      {parsed.banner && <p className="mock-banner">{parsed.banner}</p>}

      <div className={`verdict ${className(parsed.answer)}`}>
        <p className="verdict-question">Can this file be used for modelling?</p>
        <span className="verdict-answer" data-testid="verdict-answer">
          {parsed.answer}
        </span>
        {parsed.answerNote && <p>{parsed.answerNote}</p>}
        <p>
          <strong>Biggest blocker:</strong> {parsed.blocker[0].text.replace('Biggest blocker: ', '')}
        </p>
        <p>
          <strong>Checks not run:</strong>{' '}
          <Highlighted segs={withoutPrefix(parsed.notRun, 'Checks not run: ')} />
        </p>
      </div>

      {parsed.summary?.map((section) => {
        const numbered = section.title === 'Next steps'
        return (
          <section className="summary-section" key={section.title} data-testid="summary-section">
            <div className="section-head">
              <h3>{section.title}</h3>
              {section.points.length > 0 && <span className="ai-label">Written by AI</span>}
            </div>
            {section.points.length === 0 && <p className="none-text">None</p>}
            {section.points.map((point, i) => (
              <div className="point" key={i} data-testid="summary-point">
                <span className="mark" aria-hidden="true">
                  {numbered ? i + 1 : '•'}
                </span>
                <div>
                  <p>{point.text}</p>
                  {point.rules.length > 0 && (
                    <div className="rule-buttons">
                      {point.rules.map((id) => (
                        <button
                          key={id}
                          type="button"
                          className="rule-link"
                          data-testid={`open-${id}`}
                          aria-label={`Open ${label(id)} in the check results`}
                          onClick={() => onOpenRule(id)}
                        >
                          {label(id)}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </section>
        )
      })}

      <section className="summary-section">
        <h3>Patterns</h3>
        {parsed.patterns.length === 0 ? (
          <p className="none-text">None</p>
        ) : (
          <table className="patterns" aria-label="Patterns">
            <thead>
              <tr>
                <th scope="col">Repeated problem</th>
                <th scope="col">Where</th>
              </tr>
            </thead>
            <tbody>
              {parsed.patterns.map((p, i) => (
                <tr key={i} data-testid="pattern">
                  <td>{p.problem}</td>
                  <td>{p.where}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  )
}

/** The segments of a line without its leading words. */
function withoutPrefix(segs: Seg[], prefix: string): Seg[] {
  const [first, ...rest] = segs
  return first.text.startsWith(prefix) ? [{ ...first, text: first.text.slice(prefix.length) }, ...rest] : segs
}
