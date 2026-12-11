const KEY = 'sanchara.token'

export type TokenClaims = { sub: string; role: 'user' | 'admin'; exp: number }

export const readToken = () => localStorage.getItem(KEY)
export const saveToken = (token: string) => localStorage.setItem(KEY, token)
export const clearToken = () => localStorage.removeItem(KEY)

/** Read the claims the UI needs. The server still verifies the signature on every request. */
export function decodeToken(token: string | null): TokenClaims | null {
  if (!token) return null
  try {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const claims = JSON.parse(atob(part)) as TokenClaims
    if (!claims.exp || claims.exp * 1000 <= Date.now()) return null
    return claims
  } catch {
    return null
  }
}
