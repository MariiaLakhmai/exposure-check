import { useEffect, useState } from 'react'
import { getReport, retryReport, type Report } from './api'

const CHECK_AGAIN_AFTER_MS = 1000

const failed = (reason: string): Report => ({ status: 'failed', report: '', reason })

/** The AI report of one check. Asks until it is no longer pending. The check results and the
 *  report panel both read it, so it is kept in one place. */
export function useReport(oedSetId: number) {
  const [report, setReport] = useState<Report | null>(null) // null: not heard back yet
  const [retrying, setRetrying] = useState(false)

  const waiting = report === null || report.status === 'pending'
  useEffect(() => {
    if (!waiting) return
    let stopped = false
    let timer: number
    async function ask() {
      const answer = await getReport(oedSetId).catch((e: Error) => failed(e.message))
      if (stopped) return
      setReport(answer)
      if (answer.status === 'pending') timer = window.setTimeout(ask, CHECK_AGAIN_AFTER_MS)
    }
    ask()
    return () => {
      stopped = true
      window.clearTimeout(timer)
    }
  }, [oedSetId, waiting])

  async function tryAgain() {
    setRetrying(true)
    try {
      // The report may be fine and only fetching it went wrong, so look first.
      const current = await getReport(oedSetId)
      setReport(current.status === 'failed' ? await retryReport(oedSetId) : current)
    } catch (e) {
      setReport(failed((e as Error).message))
    } finally {
      setRetrying(false)
    }
  }

  return { report, writing: retrying || waiting, tryAgain }
}
