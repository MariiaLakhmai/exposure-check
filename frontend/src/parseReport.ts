// Reads the report text (section 10) into parts the screen can lay out (section 9).
// It is strict: if anything is not exactly in the format, it gives back null and the screen
// shows the plain text instead. Nothing here guesses, and nothing is ever turned into HTML.

export type Seg = { kind: 'text' | 'field' | 'rows' | 'value'; text: string }
export type Severity = 'Blocking' | 'Error' | 'Warning'
export type Answer = 'Yes' | 'Not yet' | 'No'

export interface Part {
  label: string // Possible root cause, Possible impact or Next
  fixed: string // the wording written by code
  insightLabel: string // "AI insight" or "AI insight (mock)"
  insight: string
}
export interface Issue {
  rule: string // rule ID and name
  severity: Severity
  what: Seg[]
  parts: Part[]
}
export interface ParsedReport {
  banner: string | null // the line that says a mock report is not written by AI
  issues: Issue[] // empty when the report says None
  notShown: string | null
  patterns: Seg[][] // empty when the report says None
  answer: Answer
  answerNote: string | null // what follows "Yes." in the first verdict line
  blocker: Seg[]
  notRun: Seg[]
}

const text = (t: string): Seg => ({ kind: 'text', text: t })
const seg = (kind: Seg['kind'], t: string): Seg => ({ kind, text: t })
const ROWS = /\b(rows? \d+(?:, \d+)*)/gi

/** Light highlighting of the row numbers in a line that code wrote. */
function markRows(line: string): Seg[] {
  const out: Seg[] = []
  let at = 0
  for (const m of line.matchAll(ROWS)) {
    if (m.index > at) out.push(text(line.slice(at, m.index)))
    out.push(seg('rows', m[1]))
    at = m.index + m[1].length
  }
  if (at < line.length) out.push(text(line.slice(at)))
  return out
}

/** "A, B, C" as field names. */
function fieldList(list: string): Seg[] {
  return list.split(', ').flatMap((f, i) => (i ? [text(', '), seg('field', f)] : [seg('field', f)]))
}

/** The What line of an issue, when it is the usual "N values in M rows: ..." shape. */
function whatSegs(line: string): Seg[] {
  const m = line.match(/^(\d+ values? in \d+ rows?: )(.+)\. Example: (.*) in (\S+), (row \d+)\.$/)
  if (!m) return [text(line)] // a whole-file failure: its messages are shown as they are
  const out: Seg[] = [text(m[1])]
  let at = 0
  for (const f of m[2].matchAll(/(\S+) \((rows? \d+(?:, \d+)*)\)/g)) {
    if (f.index > at) out.push(text(m[2].slice(at, f.index)))
    out.push(seg('field', f[1]), text(' ('), seg('rows', f[2]), text(')'))
    at = f.index + f[0].length
  }
  if (at < m[2].length) out.push(text(m[2].slice(at)))
  out.push(text('. Example: '), m[3].startsWith("'") ? seg('value', m[3]) : text(m[3]))
  out.push(text(' in '), seg('field', m[4]), text(', '), seg('rows', m[5]), text('.'))
  return out
}

function patternSegs(line: string): Seg[] {
  let m = line.match(/^(Row \d+)( fails more than one rule: .*)$/)
  if (m) return [seg('rows', m[1]), text(m[2])]
  m = line.match(/^(\S+)( fails more than one rule: .*)$/)
  if (m) return [seg('field', m[1]), ...markRows(m[2])]
  m = line.match(/^(.* fails in \d+ different fields: )(.*)\.$/)
  if (m) return [text(m[1]), ...fieldList(m[2]), text('.')]
  return markRows(line)
}

function notRunSegs(line: string): Seg[] {
  const out: Seg[] = []
  let at = 0
  for (const m of line.matchAll(/( on \d+ values? in )([^();]+?)( \(blocked by )/g)) {
    out.push(text(line.slice(at, m.index + m[1].length)), ...fieldList(m[2]))
    at = m.index + m[1].length + m[2].length
  }
  out.push(text(line.slice(at)))
  return out
}

const PARTS = ['Possible root cause', 'Possible impact', 'Next'] as const
const ISSUE_HEAD = /^\d+\. (.+) \((Blocking|Error|Warning)\)$/
const INSIGHT = /^(.*?) (AI insight(?: \(mock\))?): (.*)$/

function parseIssue(block: string[]): Issue | null {
  const head = block[0].match(ISSUE_HEAD)
  if (!head || block.length !== 5 || !block[1].startsWith('   What: ')) return null
  const parts: Part[] = []
  for (const [i, label] of PARTS.entries()) {
    const prefix = `   ${label}: `
    const line = block[i + 2]
    const m = line.startsWith(prefix) ? line.slice(prefix.length).match(INSIGHT) : null
    if (!m) return null
    parts.push({ label, fixed: m[1], insightLabel: m[2], insight: m[3] })
  }
  return {
    rule: head[1],
    severity: head[2] as Severity,
    what: whatSegs(block[1].slice('   What: '.length)),
    parts,
  }
}

export function parseReport(report: string): ParsedReport | null {
  let lines = report.split('\n').filter((l) => l.trim() !== '')
  let banner: string | null = null
  if (lines[0]?.startsWith('MOCK REPORT.')) [banner, ...lines] = lines

  const at = ['Top issues', 'Patterns', 'Verdict'].map((h) => lines.indexOf(h))
  if (at[0] !== 0 || at[1] < 1 || at[2] < at[1] + 1) return null
  const top = lines.slice(1, at[1])
  const pat = lines.slice(at[1] + 1, at[2])
  const ver = lines.slice(at[2] + 1)

  let notShown: string | null = null
  if (top.length && /^Not shown: .*\.$/.test(top[top.length - 1])) notShown = top.pop() ?? null
  const issues: Issue[] = []
  if (!(top.length === 1 && top[0] === 'None')) {
    const blocks: string[][] = []
    for (const line of top) {
      if (/^\d+\. /.test(line)) blocks.push([line])
      else if (blocks.length && line.startsWith('   ')) blocks[blocks.length - 1].push(line)
      else return null
    }
    if (!blocks.length) return null
    for (const block of blocks) {
      const issue = parseIssue(block)
      if (!issue) return null
      issues.push(issue)
    }
  }

  const patterns: Seg[][] = []
  if (!(pat.length === 1 && pat[0] === 'None')) {
    if (!pat.length || !pat.every((l) => l.startsWith('- '))) return null
    for (const l of pat) patterns.push(patternSegs(l.slice(2)))
  }

  if (ver.length !== 3) return null
  const answer = ver[0].match(/^(Yes|Not yet|No)\.(?: (.*))?$/)
  if (!answer || !ver[1].startsWith('Biggest blocker: ') || !ver[2].startsWith('Checks not run: '))
    return null
  return {
    banner,
    issues,
    notShown,
    patterns,
    answer: answer[1] as Answer,
    answerNote: answer[2] ?? null,
    blocker: [text(ver[1])],
    notRun: notRunSegs(ver[2]),
  }
}
