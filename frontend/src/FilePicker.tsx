import { useEffect, useState } from 'react'
import { getSamples } from './api'

interface Props {
  busy: boolean
  onSample: (name: string) => void
  onFile: (file: File) => void
}

export function FilePicker({ busy, onSample, onFile }: Props) {
  const [samples, setSamples] = useState<string[]>([])
  const [chosen, setChosen] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    getSamples().then(setSamples, (e: Error) => setError(e.message))
  }, [])

  return (
    <section className="card">
      <div className="picker">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            onSample(chosen)
          }}
        >
          <div>
            <label htmlFor="sample">Sample file</label>
            <select id="sample" value={chosen} onChange={(e) => setChosen(e.target.value)}>
              <option value="">Choose a sample…</option>
              {samples.map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </div>
          <button disabled={busy || !chosen}>Check sample</button>
        </form>
        <div>
          <label htmlFor="file">Or upload an OED Location CSV</label>
          <input
            id="file"
            type="file"
            accept=".csv"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0]
              event.target.value = '' // so the same file can be chosen again
              if (file) onFile(file)
            }}
          />
        </div>
      </div>
      {error && <p className="error">{error}</p>}
    </section>
  )
}
