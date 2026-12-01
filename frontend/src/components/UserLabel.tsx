import { useEffect, useState } from 'react'
import { getUser } from '../api/client'

const known = new Map<string, string>()

/** Shows a user's display name for an id. Falls back to the id if it cannot be found. */
export function UserLabel({ id }: { id: string | null }) {
  const [name, setName] = useState<string | null>(id ? (known.get(id) ?? null) : null)
  useEffect(() => {
    if (!id || known.has(id)) {
      setName(id ? (known.get(id) ?? null) : null)
      return
    }
    let live = true
    getUser(id)
      .then((u) => {
        known.set(id, u.name)
        if (live) setName(u.name)
      })
      .catch(() => live && setName(id))
    return () => {
      live = false
    }
  }, [id])
  return <>{id ? (name ?? id) : ''}</>
}
