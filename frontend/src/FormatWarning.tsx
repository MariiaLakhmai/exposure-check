// Shown when the report does not follow the required format (section 10).
export function FormatWarning({ problems }: { problems?: string[] }) {
  if (!problems?.length) return null
  return (
    <div className="number-warning" role="note">
      <p>
        <strong>Warning:</strong> this report does not follow the required format, so check it
        carefully:
      </p>
      <ul>
        {problems.map((problem) => (
          <li key={problem}>{problem}</li>
        ))}
      </ul>
    </div>
  )
}
