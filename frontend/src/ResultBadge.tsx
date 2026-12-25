import type { Outcome } from './api'

/** What the screen calls a result: "N/A" for Not applicable. The saved data keeps the full words. */
export const shortOutcome = (result: Outcome) => (result === 'Not applicable' ? 'N/A' : result)

export function ResultBadge({ result }: { result: Outcome }) {
  return (
    <span className={`result ${result.toLowerCase().replace(' ', '-')}`}>{shortOutcome(result)}</span>
  )
}

