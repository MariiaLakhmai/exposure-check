import { Fragment, useState } from 'react'
import { AffectedRows } from './AffectedRows'
import type { Outcome, RuleSummary } from './api'
import { InfoTip } from './InfoTip'
import { ResultBadge } from './ResultBadge'

const COUNTS: Outcome[] = ['Failed', 'Not run', 'Not applicable', 'Passed']

export function RuleResults({ uploadId, rules }: { uploadId: number; rules: RuleSummary[] }) {
  const [open, setOpen] = useState('') // the rule whose rows are showing

  return (
    <section className="card">
      <h2>Rule results</h2>
      <p className="intro">Click a rule to see the affected rows.</p>
      <div className="table-scroll">
        <table aria-label="Rule results">
          <thead>
            <tr>
              <th>Rule</th>
              <th>Result</th>
              <th>Severity</th>
              {COUNTS.map((name) => (
                <th key={name} className="number">
                  {name}
                </th>
              ))}
              <th>Message</th>
            </tr>
          </thead>
          <tbody>
            {rules.map((rule) => (
              <Fragment key={rule.rule_id}>
                <tr
                  className="rule"
                  data-testid={`rule-${rule.rule_id}`}
                  onClick={() => setOpen(open === rule.rule_id ? '' : rule.rule_id)}
                >
                  <td>
                    <button type="button" aria-expanded={open === rule.rule_id}>
                      {open === rule.rule_id ? '▾' : '▸'} {rule.rule_id} {rule.rule_name}
                    </button>
                    <InfoTip label={`About ${rule.rule_id} ${rule.rule_name}`} text={rule.description} />
                  </td>
                  <td data-testid="result">
                    <ResultBadge result={rule.result} />
                  </td>
                  <td data-testid="severity">
                    <span className={`severity ${rule.severity.toLowerCase()}`}>{rule.severity}</span>
                  </td>
                  {COUNTS.map((name) => (
                    <td key={name} className="number" data-testid={`count-${name}`}>
                      {rule.counts[name]}
                    </td>
                  ))}
                  <td data-testid="messages">
                    {rule.messages.map((message) => (
                      <div key={message}>{message}</div>
                    ))}
                  </td>
                </tr>
                {open === rule.rule_id && (
                  <tr className="affected" data-testid={`affected-${rule.rule_id}`}>
                    <td colSpan={COUNTS.length + 4}>
                      <AffectedRows uploadId={uploadId} rule={rule} />
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
