import type { RuleSummary } from './api'

// Shown when a Blocking rule fails, because other checks could then not run.
export function WarningBanner({ rules }: { rules: RuleSummary[] }) {
  const blocking = rules.filter((r) => r.severity === 'Blocking' && r.result === 'Failed')
  if (blocking.length === 0) return null

  return (
    <section className="banner" aria-label="Warning">
      <p>
        <strong>Warning: some checks could not run</strong>
      </p>
      <ul>
        {blocking.map((rule) => (
          <li key={rule.rule_id}>
            <strong>
              {rule.rule_id} {rule.rule_name}
            </strong>
            {rule.messages.map((message) => (
              <div key={message}>{message}</div>
            ))}
          </li>
        ))}
      </ul>
    </section>
  )
}
