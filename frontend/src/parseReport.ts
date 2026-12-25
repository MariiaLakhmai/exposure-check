// Reads the report text (section 10) into parts the screen can lay out (section 9).
// It is strict: if anything is not exactly in the format, it gives back null and the screen
// shows the plain text instead. Nothing here guesses, and nothing is ever turned into HTML.

export type Seg = { kind: 'text' | 'field'; text: string }
export type Answer = 'Yes' | 'Not yet' | 'No'

export interface Part {
  label: string // Possible root cause, Possible impact or Next
  fixed: string // the wording written by code
  insight: string // the AI's words; in a mock report, a note that none were written
}
export interface Issue {
  ruleId: string
  rule: string // rule ID and name
  parts: Part[]
}
export interface SummaryPoint {
  text: string // the AI's words; in a mock report, a note that none were written
  rules: string[] // the IDs of the failed rules the point is based on
}
export interface SummarySection {
  title: string // Main root causes, Overall impact or Next steps
  points: SummaryPoint[] // empty when the report says None
}
export interface PatternRow {
  problem: string // what comes before the first colon, as saved
  where: string // what comes after it, as saved
}
export interface ParsedReport {
  banner: string | null // the line that says a mock report is not written by AI
  issues: Issue[] // the top issues, with the AI's insights; empty when the report says None
  patterns: PatternRow[] // empty when the report says None
  summary: SummarySection[] | null // null for a report saved before the Summary existed
  answer: Answer
  answerNote: string | null // what follows "Yes." in the first verdict line
  blocker: Seg[]
  notRun: Seg[]
}

const text = (t: string): Seg => ({ kind: 'text', text: t })
const seg = (kind: Seg['kind'], t: string): Seg => ({ kind, text: t })

/** "A, B, C" as field names. */
function fieldList(list: string): Seg[] {
  return list.split(', ').flatMap((f, i) => (i ? [text(', '), seg('field', f)] : [seg('field', f)]))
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
const ISSUE_HEAD = /^\d+\. (\S+) (.+) \((Blocking|Error|Warning)\)$/
const INSIGHT = /^(.*?) AI insight( \(mock\))?: (.*)$/

function parseIssue(block: string[]): Issue | null {
  const head = block[0].match(ISSUE_HEAD)
  if (!head || block.length !== 5 || !block[1].startsWith('   What: ')) return null
  const parts: Part[] = []
  for (const [i, label] of PARTS.entries()) {
    const prefix = `   ${label}: `
    const line = block[i + 2]
    const m = line.startsWith(prefix) ? line.slice(prefix.length).match(INSIGHT) : null
    if (!m) return null
    parts.push({ label, fixed: m[1], insight: m[3] })
  }
  return { ruleId: head[1], rule: `${head[1]} ${head[2]}`, parts }
}

const SUMMARY_TITLES = ['Main root causes', 'Overall impact', 'Next steps']
const MOCK_SUMMARY = 'AI summary (mock): not written, no AI was used.'
const POINT = /^(.*\S)\s*\[([^[\]]*)\]$/

function parsePoint(line: string): SummaryPoint | null {
  if (line === `- ${MOCK_SUMMARY}`) return { text: 'Not written, no AI was used.', rules: [] }
  const m = line.startsWith('- ') ? line.slice(2).match(POINT) : null
  const rules = m ? m[2].split(',').map((r) => r.trim()) : []
  if (!m || !rules.length || rules.some((r) => !/^[A-Z]{2}\d+[a-z]?$/.test(r))) return null
  return { text: m[1], rules }
}

function parseSummary(body: string[]): SummarySection[] | null {
  const sections: SummarySection[] = []
  for (const line of body) {
    if (line.endsWith(':') && SUMMARY_TITLES.includes(line.slice(0, -1))) {
      sections.push({ title: line.slice(0, -1), points: [] })
    } else if (!sections.length) return null
    else if (line === 'None') sections[sections.length - 1].points.push({ text: 'None', rules: [] })
    else {
      const point = parsePoint(line)
      if (!point) return null
      sections[sections.length - 1].points.push(point)
    }
  }
  if (sections.map((s) => s.title).join() !== SUMMARY_TITLES.join()) return null
  for (const s of sections) {
    const none = s.points.some((p) => p.text === 'None' && !p.rules.length)
    if (!s.points.length || (none && s.points.length > 1)) return null
    if (none) s.points = []
  }
  return sections
}

function parsePatterns(pat: string[]): PatternRow[] | null {
  if (pat.length === 1 && pat[0] === 'None') return []
  if (!pat.length || !pat.every((l) => l.startsWith('- '))) return null
  return pat.map((l) => {
    const line = l.slice(2)
    const colon = line.indexOf(': ')
    if (colon < 0) return { problem: line, where: '' }
    return { problem: line.slice(0, colon), where: line.slice(colon + 2).replace(/\.$/, '') }
  })
}

export function parseReport(report: string): ParsedReport | null {
  let lines = report.split('\n').filter((l) => l.trim() !== '')
  let banner: string | null = null
  if (lines[0]?.startsWith('MOCK REPORT.')) [banner, ...lines] = lines

  // A report saved before the Summary existed has no Summary heading, and is laid out without it.
  const hasSummary = lines.includes('Summary')
  const headings = hasSummary
    ? ['Top issues', 'Patterns', 'Summary', 'Verdict']
    : ['Top issues', 'Patterns', 'Verdict']
  const at = headings.map((h) => lines.indexOf(h))
  if (at[0] !== 0 || at.some((n, i) => i > 0 && n < at[i - 1] + 1)) return null
  const sectionOf = (h: string) => {
    const i = headings.indexOf(h)
    return lines.slice(at[i] + 1, at[i + 1] ?? lines.length)
  }
  const top = sectionOf('Top issues')
  const ver = sectionOf('Verdict')

  if (top.length && /^Not shown: .*\.$/.test(top[top.length - 1])) top.pop()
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

  const patterns = parsePatterns(sectionOf('Patterns'))
  if (!patterns) return null
  const summary = hasSummary ? parseSummary(sectionOf('Summary')) : null
  if (hasSummary && !summary) return null

  if (ver.length !== 3) return null
  const answer = ver[0].match(/^(Yes|Not yet|No)\.(?: (.*))?$/)
  if (!answer || !ver[1].startsWith('Biggest blocker: ') || !ver[2].startsWith('Checks not run: '))
    return null
  return {
    banner,
    issues,
    patterns,
    summary,
    answer: answer[1] as Answer,
    answerNote: answer[2] ?? null,
    blocker: [text(ver[1])],
    notRun: notRunSegs(ver[2]),
  }
}
