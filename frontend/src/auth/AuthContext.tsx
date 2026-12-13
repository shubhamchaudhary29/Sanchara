import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api, UNAUTHORIZED_EVENT } from '../api'
import { clearToken, decodeToken, readToken, saveToken } from './token'

type AuthState = {
  userId: string | null
  isLoggedIn: boolean
  isAdmin: boolean
  login: (email: string, password: string) => Promise<void>
  /** Store a token the server just issued (after verifying an email or signing in with Google). */
  signIn: (token: string) => void
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => (decodeToken(readToken()) ? readToken() : null))

  const logout = useCallback(() => {
    clearToken()
    setToken(null)
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const { access_token } = await api.request<{ access_token: string }>('/api/auth/login', {
      method: 'POST',
      body: { email, password },
    })
    saveToken(access_token)
    setToken(access_token)
  }, [])

  const signIn = useCallback((access: string) => {
    saveToken(access)
    setToken(access)
  }, [])

  // Any 401 from the API (expired or revoked session) logs the user out.
  useEffect(() => {
    window.addEventListener(UNAUTHORIZED_EVENT, logout)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, logout)
  }, [logout])

  const value = useMemo<AuthState>(() => {
    const claims = decodeToken(token)
    return {
      userId: claims?.sub ?? null,
      isLoggedIn: claims !== null,
      isAdmin: claims?.role === 'admin',
      login,
      signIn,
      logout,
    }
  }, [token, login, signIn, logout])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>')
  return context
}
