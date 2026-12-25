// Talks to the backend. Values are passed on exactly as the backend sends them.

export type Outcome = 'Failed' | 'Not run' | 'Not applicable' | 'Passed'

export interface Upload {
  oed_set_id: number
  file_name: string
  row_count: number | null // null when the file could not be read
}

export interface RuleSummary {
  rule_id: string
  rule_name: string
  description: string // plain English, for the info icon
  result: Outcome
  severity: string
  counts: Record<Outcome, number>
  messages: string[]
  fields: string[] // the fields that failed, by the first row each fails in
  passed_text: string // a short sentence for when the rule passed
  required_columns: string[] // only SF01: the columns it checks for
  root_cause: string // the fixed wording for a failed rule
  impact: string
  next_step: string
  whole_file: boolean // skipped as a whole because the file was stopped: no counts
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, init)
  } catch {
    throw new Error('Could not reach the backend. Is it running?')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(
      typeof body?.detail === 'string'
        ? body.detail
        : `The backend did not answer properly (error ${response.status}). Is it running?`,
    )
  }
  return response.json()
}

export const getSamples = () => request<string[]>('/samples')

export function createUpload(source: { sample: string } | { file: File }) {
  const form = new FormData()
  if ('sample' in source) form.append('sample', source.sample)
  else form.append('file', source.file)
  return request<Upload>('/oed-sets', { method: 'POST', body: form })
}

export const getResults = (id: number) => request<RuleSummary[]>(`/oed-sets/${id}/check-results`)

export interface AffectedRow {
  field: string
  row: number | null
  line: number | null // only for a file that cannot be read (FL01)
  result: Outcome
  value: string
  message: string
}

export const getAffectedRows = (id: number, ruleId: string) =>
  request<AffectedRow[]>(`/oed-sets/${id}/check-results/${ruleId}`)

export const resultsCsvUrl = (id: number) => `/api/oed-sets/${id}/check-results.csv`

export interface Report {
  status: 'pending' | 'ready' | 'failed'
  report: string // only when ready
  reason: string // only when failed
  model?: string // the model that wrote the report
  unverified_numbers?: string[] // numbers in the report that are not in the check results
  format_problems?: string[] // what is wrong with the report's format
}

export interface HistoryFile {
  oed_file_id: number
  file_type: string
  file_name: string
  row_count: number | null // null when the file could not be read
}

export interface HistorySet {
  oed_set_id: number
  uploaded_at: string // UTC
  files: HistoryFile[]
}

export const getHistory = () => request<HistorySet[]>('/oed-sets')

export const getReport = (id: number) => request<Report>(`/oed-sets/${id}/report`)

export const retryReport = (id: number) =>
  request<Report>(`/oed-sets/${id}/report`, { method: 'POST' })

export const askQuestion = (id: number, question: string) =>
  request<{ answer: string; model?: string; unverified_numbers?: string[] }>(`/oed-sets/${id}/questions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
