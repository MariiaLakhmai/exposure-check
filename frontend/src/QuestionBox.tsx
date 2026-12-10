import { useState } from 'react'
import { askQuestion } from './api'

export function QuestionBox({ uploadId }: { uploadId: number }) {
  const [question, setQuestion] = useState('')
  const [answers, setAnswers] = useState<{ question: string; answer: string }[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function ask() {
    setBusy(true)
    setError('')
    try {
      const { answer } = await askQuestion(uploadId, question)
      setAnswers((earlier) => [...earlier, { question, answer }])
      setQuestion('')
    } catch (e) {
      setError((e as Error).message) // the question stays in the box
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" aria-label="Questions">
      <h2>Ask about the results</h2>
      <form
        className="ask"
        onSubmit={(event) => {
          event.preventDefault()
          ask()
        }}
      >
        <input
          type="text"
          aria-label="Your question"
          placeholder="Which fields have the most errors?"
          value={question}
          disabled={busy}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button disabled={busy || !question.trim()}>{busy ? 'Asking…' : 'Ask'}</button>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <ul className="answers">
        {answers.map((entry, index) => (
          <li key={index}>
            <p className="question">{entry.question}</p>
            <p>{entry.answer}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}
