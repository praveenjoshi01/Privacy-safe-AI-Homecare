import { useCallback, useEffect, useState } from 'react'

export type Loaded<T> =
  | { state: 'loading' }
  | { state: 'error'; message: string }
  | { state: 'ready'; data: T }

/** Load once when `key` changes. Never polls: every read is audited. */
export function useLoad<T>(load: () => Promise<T>, key: string) {
  const [result, setResult] = useState<Loaded<T>>({ state: 'loading' })
  const [nonce, setNonce] = useState(0)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(load, [key])

  useEffect(() => {
    let live = true
    setResult({ state: 'loading' })
    run().then(
      (data) => live && setResult({ state: 'ready', data }),
      (e: Error) => live && setResult({ state: 'error', message: e.message }),
    )
    return () => {
      live = false
    }
  }, [run, nonce])

  const reload = () => setNonce((n) => n + 1)
  const set = (data: T) => setResult({ state: 'ready', data })
  return { result, reload, set }
}
