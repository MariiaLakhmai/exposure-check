import { useEffect, useState } from 'react'
import { AffectedRows } from './AffectedRows'
import { resultsCsvUrl, type Outcome, type RuleSummary, type Upload } from './api'
import { InfoTip } from './InfoTip'
import { blockedBy } from './blocked'
import type { Issue } from './parseReport'
import { ResultBadge, shortOutcome } from './ResultBadge'

const COUNTS: Outcome[] = ['Failed', 'Not run', 'Not applicable', 'Passed']

// A rule goes in the group that matches the start of its ID, so a new rule appears in its
// group without any change here. Only the field checks show counts.
const GROUPS = [
  { prefix: 'FL', name: 'File checks', counts: false },
  { prefix: 'SF', name: 'Field checks', counts: true },
]
const OTHER = { prefix: '', name: 'Other checks', counts: true }
const groupOf = (rule: RuleSummary) =>
  GROUPS.find((g) => rule.rule_id.startsWith(g.prefix)) ?? OTHER

const RIGHT = 'M7 4l5 5-5 5'
const DOWN = 'M4 7l5 5 5-5'
const Arrow = ({ open }: { open: boolean }) => (
  <svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d={open ? DOWN : RIGHT} />
  </svg>
)

type Tab = 'all' | Outcome
const NOTHING_TO_CHECK = 'Nothing to check in this file'

const RESULT_HELP = (
  <>
    <span className="tip-item">
      <strong>Failed:</strong> the check ran and found a problem.
    </span>
    <span className="tip-item">
      <strong>Not run:</strong> the check was skipped because another rule failed first.
    </span>
    <span className="tip-item">
      <strong>N/A (not applicable):</strong> there was nothing to check, such as an empty optional
      value.
    </span>
    <span className="tip-item">
      <strong>Passed:</strong> the check ran and found no problem.
    </span>
  </>
)

/** The first message of a rule, and how many more there are. */
function Messages({ messages, blocked = false }: { messages: string[]; blocked?: boolean }) {
  return (
    <>
      <span className="note-text">{blocked ? blockedBy(messages[0]) : messages[0]}</span>
      {messages.length > 1 && <span className="more"> +{messages.length - 1} more</span>}
    </>
  )
}

/** The second line of a rule: what failed, or why it passed. */
function Note({ rule, fieldChecks }: { rule: RuleSummary; fieldChecks: boolean }) {
  switch (rule.result) {
    case 'Failed':
      return fieldChecks && rule.fields.length ? (
        <span className="note-text">{rule.fields.join(', ')}</span>
      ) : (
        <Messages messages={rule.messages} />
      )
    case 'Not run':
      return <Messages messages={rule.messages} blocked />
    case 'Not applicable':
      return <span className="note-text">{NOTHING_TO_CHECK}</span>
    default:
      return <span className="note-text">{rule.passed_text}</span>
  }
}

/** The AI's insights for the rules in the report: still being written, not available (the report
 *  failed or cannot be laid out), or the report's top issues. */
export type Insights = 'writing' | 'none' | Issue[]

interface Props {
  upload: Upload
  rules: RuleSummary[]
  open: string // the rule whose rows are showing
  reveal: number // changes each time the report asks for a rule to be shown
  onToggle: (ruleId: string) => void
  insights: Insights
}

/** What a failed rule's fixed wording says, side by side, each with the AI's insight below it. */
function Causes({ rule, insights }: { rule: RuleSummary; insights: Insights }) {
  const issue = Array.isArray(insights) ? insights.find((i) => i.ruleId === rule.rule_id) : undefined
  const parts = [
    ['Possible root cause', rule.root_cause],
    ['Possible impact', rule.impact],
    ['Next', rule.next_step],
  ]
  return (
    <div className="causes">
      {parts.map(([label, fixed]) => {
        const insight = issue?.parts.find((p) => p.label === label)?.insight
        return (
          <div className="cause" key={label}>
            <h4>{label}</h4>
            <p>{fixed}</p>
            {insights === 'writing' ? (
              <p className="insight" role="status">
                Writing AI insight…
              </p>
            ) : insight ? (
              <p className="insight">
                <strong>AI insight:</strong> {insight}
              </p>
            ) : null}
          </div>
        )
      })}
    </div>
  )
}

export function RuleResults({ upload, rules, open, reveal, onToggle, insights }: Props) {
  const [tab, setTab] = useState<Tab>('all')
  const [query, setQuery] = useState('')
  const [shut, setShut] = useState<Record<string, boolean>>({}) // groups the user has closed

  const text = (r: RuleSummary) =>
    [r.rule_id, r.rule_name, ...r.fields, ...r.messages, r.passed_text].join(' ').toLowerCase()
  const shows = (r: RuleSummary, forTab: Tab, forQuery: string) =>
    (forTab === 'all' || r.result === forTab) && text(r).includes(forQuery.trim().toLowerCase())

  // A rule opened from elsewhere (the report) must be visible: clear or open whatever hides it.
  useEffect(() => {
    const rule = rules.find((r) => r.rule_id === open)
    if (!rule) return
    if (!shows(rule, tab, query)) {
      setTab('all')
      setQuery('')
    }
    if (shut[groupOf(rule).name]) setShut({ ...shut, [groupOf(rule).name]: false })
    // Look for the rule once the screen has been redrawn, and bring it into view.
    const id = window.setTimeout(() => {
      document
        .querySelector(`[data-testid="rule-${CSS.escape(rule.rule_id)}"]`)
        ?.scrollIntoView({ block: 'nearest' })
    }, 0)
    return () => window.clearTimeout(id)
    // Only when a rule is opened, not when the user later filters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, reveal])

  const count = (outcome: Outcome) => rules.filter((r) => r.result === outcome).length
  // "Not run" and "Not applicable" are filters only when some rule has that result.
  const tabs: [Tab, string][] = [
    ['all', `All ${rules.length}`],
    ['Failed', `Failed ${count('Failed')}`],
    ['Passed', `Passed ${count('Passed')}`],
    ...(['Not run', 'Not applicable'] as Outcome[])
      .filter((o) => count(o) > 0)
      .map((o): [Tab, string] => [o, `${shortOutcome(o)} ${count(o)}`]),
  ]

  const visible = rules.filter((r) => shows(r, tab, query))
  const groups = [...GROUPS, OTHER]
    .map((group) => ({
      group,
      rules: visible.filter((r) => groupOf(r) === group),
      all: rules.filter((r) => groupOf(r) === group), // the totals count the whole group
    }))
    .filter((g) => g.rules.length > 0)

  function tally(list: RuleSummary[]) {
    const n = (o: Outcome) => list.filter((r) => r.result === o).length
    const parts = [`${n('Failed')} failed`, `${n('Passed')} passed`]
    if (n('Not run')) parts.push(`${n('Not run')} not run`)
    if (n('Not applicable')) parts.push(`${n('Not applicable')} N/A`)
    return parts.join(', ')
  }

  return (
    <section className="card results" aria-label="Check results">
      <div className="results-top">
        <div className="summary">
          <div>
            <div className="heading-row">
              <h2>Check results</h2>
              <InfoTip label="What the four results mean" text={RESULT_HELP} />
            </div>
            <p>
              <strong data-testid="file-name">{upload.file_name}</strong>
              {', '}
              {upload.row_count === null
                ? 'row count unknown: the file could not be read'
                : `${upload.row_count} rows`}
            </p>
          </div>
          <a className="button secondary" href={resultsCsvUrl(upload.oed_set_id)} download>
            Export CSV
          </a>
        </div>
        <div className="controls">
          <div className="tabs" role="group" aria-label="Show">
            {tabs.map(([key, label]) => (
              <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>
                {label}
              </button>
            ))}
          </div>
          <label htmlFor="find" className="visually-hidden">
            Find a rule or field
          </label>
          <input
            id="find"
            type="search"
            placeholder="Find a rule or field"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </div>

      <div className="rules-scroll">
        <div className="rules-inner">
          {groups.map(({ group, rules: inGroup, all }) => {
            const isShut = !!shut[group.name]
            return (
              <div key={group.name}>
                <button
                  type="button"
                  className="group-button"
                  aria-expanded={!isShut}
                  onClick={() => setShut({ ...shut, [group.name]: !isShut })}
                >
                  <Arrow open={!isShut} />
                  <span className="group-name">{group.name}</span>
                  <span className="tally">{tally(all)}</span>
                </button>
                {!isShut && (
                  <>
                    <div className="rule-columns head" aria-hidden="true">
                      <span />
                      <span>Rule</span>
                      <span>Severity</span>
                      <span className="num">{group.counts ? 'Failed' : ''}</span>
                      <span className="num">{group.counts ? 'Not run' : ''}</span>
                      <span className="num">{group.counts ? 'N/A' : ''}</span>
                      <span className="num">{group.counts ? 'Passed' : ''}</span>
                      <span className="result-head">Result</span>
                    </div>
                    <ul className="rules">
                      {inGroup.map((rule) => {
                        const isOpen = open === rule.rule_id
                        return (
                          <li key={rule.rule_id} className={isOpen ? 'open' : undefined}>
                            <div data-testid={`rule-${rule.rule_id}`}>
                              <button
                                type="button"
                                className="rule-columns rule-button"
                                aria-expanded={isOpen}
                                onClick={() => onToggle(rule.rule_id)}
                              >
                                <Arrow open={isOpen} />
                                <span className="rule-title">
                                  <span className="rule-name" data-testid="name">
                                    <span className="rule-id">{rule.rule_id}</span> {rule.rule_name}
                                  </span>
                                  <span className="rule-note">
                                    <Note rule={rule} fieldChecks={group.counts} />
                                  </span>
                                </span>
                                <span className="rule-facts">
                                <span className="severity" data-testid="severity">
                                  {rule.severity}
                                </span>
                                {COUNTS.map((name) =>
                                  group.counts ? (
                                    <span
                                      key={name}
                                      className={`num count${
                                        rule.counts[name] > 0 && name === 'Failed'
                                          ? ' bad'
                                          : rule.counts[name] > 0 && name === 'Not run'
                                            ? ' strong'
                                            : ''
                                      }`}
                                      data-testid={`count-${name}`}
                                      data-label={shortOutcome(name)}
                                    >
                                      {rule.whole_file ? '' : rule.counts[name]}
                                    </span>
                                  ) : (
                                    <span key={name} />
                                  ),
                                )}
                                </span>
                                <span className="result-cell" data-testid="result">
                                  <ResultBadge result={rule.result} />
                                </span>
                              </button>
                            </div>
                            {isOpen && (
                              <div className="rule-detail" data-testid={`affected-${rule.rule_id}`}>
                                <p>
                                  <strong>What it checks.</strong> {rule.description}
                                </p>
                                {rule.required_columns.length > 0 && (
                                  <p>
                                    <strong>Required columns.</strong> {rule.required_columns.join(', ')}
                                  </p>
                                )}
                                <AffectedRows oedSetId={upload.oed_set_id} ruleId={rule.rule_id} />
                                {rule.result === 'Failed' && <Causes rule={rule} insights={insights} />}
                              </div>
                            )}
                          </li>
                        )
                      })}
                    </ul>
                  </>
                )}
              </div>
            )
          })}
          {groups.length === 0 && (
            <p className="no-match">No rule matches. Clear the search or choose All.</p>
          )}
        </div>
      </div>
    </section>
  )
}
