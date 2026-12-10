// Which model wrote the text above. Nothing is shown if it was not recorded.
export function ModelName({ model }: { model?: string }) {
  if (!model) return null
  return <p className="model-name">Model: {model}</p>
}
