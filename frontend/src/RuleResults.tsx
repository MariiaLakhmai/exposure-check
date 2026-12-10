import type { Outcome, RuleSummary } from './api'
import { ResultBadge } from './ResultBadge'

const COUNTS: Outcome[] = ['Failed', 'Not run', 'Not applicable', 'Passed']

export function RuleResults({ rules }: { rules: RuleSummary[] }) {
  return (
    <section className="card">
      <h2>Rule results</h2>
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
              <tr key={rule.rule_id} data-testid={`rule-${rule.rule_id}`}>
                <td>{rule.rule_id}</td>
                <td data-testid="result">
                  <ResultBadge result={rule.result} />
                </td>
                <td data-testid="severity">{rule.severity}</td>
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
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
