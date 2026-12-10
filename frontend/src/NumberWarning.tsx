// Shown when the AI wrote a number that the check results do not contain.
export function NumberWarning({ numbers }: { numbers?: string[] }) {
  if (!numbers?.length) return null
  return (
    <p className="number-warning" role="note">
      <strong>Warning:</strong> these numbers are not in the check results, so do not rely on them:{' '}
      {numbers.join(', ')}
    </p>
  )
}
