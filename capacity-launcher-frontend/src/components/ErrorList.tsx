export function ErrorList({ title = 'Something went wrong', messages }: { title?: string; messages: string[] }) {
  if (messages.length === 0) return null
  return (
    <div className="alert alert-error" role="alert">
      <strong>{title}</strong>
      <ul>
        {messages.map((message, i) => (
          <li key={i}>{message}</li>
        ))}
      </ul>
    </div>
  )
}
