import type { Outcome } from './api'

export function ResultBadge({ result }: { result: Outcome }) {
  return <span className={`result ${result.toLowerCase().replace(' ', '-')}`}>{result}</span>
}
