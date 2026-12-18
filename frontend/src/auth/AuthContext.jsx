import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { authApi } from '../services/authApi.js'

const AuthContext = createContext(null)
const TOKEN_KEY = 'ocjp_access_token'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(sessionStorage.getItem(TOKEN_KEY)))

  useEffect(() => {
    function handleUnauthorized() {
      sessionStorage.removeItem(TOKEN_KEY)
      setToken(null)
      setUser(null)
    }
    window.addEventListener('ocjp:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('ocjp:unauthorized', handleUnauthorized)
  }, [])

  useEffect(() => {
    let active = true
    if (!token) {
      setLoading(false)
      return () => { active = false }
    }
    setLoading(true)
    authApi.me(token)
      .then((profile) => {
        if (active) setUser(profile)
      })
      .catch(() => {
        if (active) {
          sessionStorage.removeItem(TOKEN_KEY)
          setToken(null)
          setUser(null)
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [token])

  const value = useMemo(() => ({
    user,
    token,
    loading,
    async login(email, password) {
      const result = await authApi.login(email, password)
      const profile = await authApi.me(result.access_token)
      sessionStorage.setItem(TOKEN_KEY, result.access_token)
      setToken(result.access_token)
      setUser(profile)
      return profile
    },
    async register(fullName, email, password) {
      return authApi.register(fullName, email, password)
    },
    async refreshProfile() {
      if (!token) return null
      const profile = await authApi.me(token)
      setUser(profile)
      return profile
    },
    logout() {
      sessionStorage.removeItem(TOKEN_KEY)
      setToken(null)
      setUser(null)
    },
  }), [user, token, loading])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}
