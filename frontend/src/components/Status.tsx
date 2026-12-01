import type { Loaded } from './useLoad'

export function Waiting<T>({
  result,
  children,
}: {
  result: Loaded<T>
  children: (data: T) => React.ReactNode
}) {
  if (result.state === 'loading') return <p role="status">Loading…</p>
  if (result.state === 'error')
    return (
      <p role="alert" className="error">
        {result.message}
      </p>
    )
  return <>{children(result.data)}</>
}

export function ErrorLine({ message }: { message: string | null }) {
  return message ? (
    <p role="alert" className="error">
      {message}
    </p>
  ) : null
}
