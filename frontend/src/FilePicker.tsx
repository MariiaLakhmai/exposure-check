import { useEffect, useState } from 'react'
import { getSamples } from './api'

interface Props {
  busy: boolean
  onSample: (name: string) => void
  onFile: (file: File) => void
}

/** The sample picker and the upload button. They sit in the page header. */
export function FilePicker({ busy, onSample, onFile }: Props) {
  const [samples, setSamples] = useState<string[]>([])
  const [chosen, setChosen] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    getSamples().then(setSamples, (e: Error) => setError(e.message))
  }, [])

  return (
    <>
      <form
        className="picker"
        onSubmit={(event) => {
          event.preventDefault()
          onSample(chosen)
        }}
      >
        <label htmlFor="sample">Sample file</label>
        <select id="sample" value={chosen} onChange={(e) => setChosen(e.target.value)}>
          <option value="">Choose a sample…</option>
          {samples.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <button disabled={busy || !chosen}>Check sample</button>
      </form>
      {/* A label styled as a button. The real file input is hidden but still works by keyboard. */}
      <label className={`button primary upload${busy ? ' disabled' : ''}`}>
        Upload Location CSV
        <input
          className="visually-hidden"
          type="file"
          accept=".csv"
          disabled={busy}
          onChange={(event) => {
            const file = event.target.files?.[0]
            event.target.value = '' // so the same file can be chosen again
            if (file) onFile(file)
          }}
        />
      </label>
      {error && <p className="error picker-error">{error}</p>}
    </>
  )
}
