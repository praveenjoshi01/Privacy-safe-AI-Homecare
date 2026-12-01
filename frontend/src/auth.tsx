import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import * as api from './api/client'
import type { User } from './api/client'

type Auth = {
  user: User | null
  ready: boolean
  signIn: (username: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

const AuthContext = createContext<Auth | null>(null)
const KEY = 'session-token'

// The token is kept for this tab only, so a reload does not log the nurse out.
function remembered(): string | null {
  try {
    return sessionStorage.getItem(KEY)
  } catch {
    return null
  }
}
function remember(value: string | null) {
  try {
    if (value) sessionStorage.setItem(KEY, value)
    else sessionStorage.removeItem(KEY)
  } catch {
    // Storage may be blocked; the app works without it.
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(false)

  const clear = useCallback(() => {
    api.setToken(null)
    remember(null)
    setUser(null)
  }, [])

  useEffect(() => {
    api.setUnauthorizedHandler(clear)
    const saved = remembered()
    if (!saved) {
      setReady(true)
      return () => api.setUnauthorizedHandler(null)
    }
    api.setToken(saved)
    api
      .getMe()
      .then(setUser)
      .catch(clear)
      .finally(() => setReady(true))
    return () => api.setUnauthorizedHandler(null)
  }, [clear])

  const value = useMemo<Auth>(
    () => ({
      user,
      ready,
      signIn: async (username, password) => {
        const reply = await api.login(username, password)
        api.setToken(reply.token)
        remember(reply.token)
        setUser(reply.user)
      },
      signOut: async () => {
        try {
          await api.logout()
        } catch {
          // The token may already be gone; leave anyway.
        }
        clear()
      },
    }),
    [user, ready, clear],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): Auth {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth needs an AuthProvider')
  return value
}
