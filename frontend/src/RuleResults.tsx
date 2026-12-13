import { useState } from 'react'
import { AffectedRows } from './AffectedRows'
import { resultsCsvUrl, type Outcome, type RuleSummary, type Upload } from './api'
import { InfoTip } from './InfoTip'
import { ResultBadge } from './ResultBadge'

const COUNTS: Outcome[] = ['Failed', 'Not run', 'Not applicable', 'Passed']

export function RuleResults({ upload, rules }: { upload: Upload; rules: RuleSummary[] }) {
  const [open, setOpen] = useState('') // the rule whose rows are showing

  return (
    <section className="card" aria-label="Check results">
      <div className="summary">
        <div>
          <h2>Check results</h2>
          <p>
            <strong data-testid="file-name">{upload.file_name}</strong>
            {' · '}
            {upload.row_count === null
              ? 'row count unknown: the file could not be read'
              : `${upload.row_count} rows`}
          </p>
        </div>
        <a className="button secondary" href={resultsCsvUrl(upload.oed_set_id)} download>
          Export CSV
        </a>
      </div>
      <p className="intro">Click a rule to see the affected rows.</p>
      <ul className="rules">
        {rules.map((rule) => (
          <li key={rule.rule_id}>
            <div
              className="rule"
              data-testid={`rule-${rule.rule_id}`}
              onClick={() => setOpen(open === rule.rule_id ? '' : rule.rule_id)}
            >
              <div className="rule-head">
                <span data-testid="name">
                  <button type="button" aria-expanded={open === rule.rule_id}>
                    {open === rule.rule_id ? '▾' : '▸'} {rule.rule_id} {rule.rule_name}
                  </button>
                  <InfoTip
                    label={`About ${rule.rule_id} ${rule.rule_name}`}
                    text={rule.description}
                  />
                </span>
                <span data-testid="result">
                  <ResultBadge result={rule.result} />
                </span>
              </div>
              <dl className="facts">
                <div>
                  <dt>Severity</dt>
                  <dd data-testid="severity">
                    <span className={`severity ${rule.severity.toLowerCase()}`}>
                      {rule.severity}
                    </span>
                  </dd>
                </div>
                {COUNTS.map((name) => (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd data-testid={`count-${name}`}>{rule.counts[name]}</dd>
                  </div>
                ))}
              </dl>
              <div className="messages" data-testid="messages">
                {rule.messages.map((message) => (
                  <p key={message}>{message}</p>
                ))}
              </div>
            </div>
            {open === rule.rule_id && (
              // Focusable so that a keyboard user can scroll a wide table sideways.
              <div className="affected table-scroll" data-testid={`affected-${rule.rule_id}`} tabIndex={0}>
                <AffectedRows oedSetId={upload.oed_set_id} rule={rule} />
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
