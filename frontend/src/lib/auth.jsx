import { createContext, useContext, useState } from 'react'
import { api } from './api'

const AuthCtx = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => JSON.parse(localStorage.getItem('cg_user') || 'null'))

  const login = async (username, password) => {
    const body = new URLSearchParams({ username, password })
    const { data } = await api.post('/auth/login', body)
    localStorage.setItem('cg_token', data.access_token)
    localStorage.setItem('cg_user', JSON.stringify(data.user))
    setUser(data.user)
  }

  const logout = () => {
    localStorage.removeItem('cg_token')
    localStorage.removeItem('cg_user')
    setUser(null)
  }

  const can = (...roles) => !!user && roles.includes(user.role)

  return <AuthCtx.Provider value={{ user, login, logout, can }}>{children}</AuthCtx.Provider>
}

export const useAuth = () => useContext(AuthCtx)
