import { useCallback, useEffect, useState } from 'react'
import { explain } from '../errors'

export type Loaded<T> =
  | { state: 'loading' }
  | { state: 'error'; message: string }
  | { state: 'ready'; data: T }

/** Load once when `key` changes. Never polls: every read is audited. */
export function useLoad<T>(load: () => Promise<T>, key: string) {
  const [result, setResult] = useState<Loaded<T>>({ state: 'loading' })
  const [nonce, setNonce] = useState(0)
  const run = useCallback(load, [key])

  useEffect(() => {
    let live = true
    setResult({ state: 'loading' })
    run().then(
      (data) => live && setResult({ state: 'ready', data }),
      (e: unknown) => live && setResult({ state: 'error', message: explain(e) }),
    )
    return () => {
      live = false
    }
  }, [run, nonce])

  const reload = () => setNonce((n) => n + 1)
  const set = (data: T) => setResult({ state: 'ready', data })
  return { result, reload, set }
}
