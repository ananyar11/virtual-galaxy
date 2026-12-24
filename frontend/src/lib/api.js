import axios from 'axios'

export const api = axios.create({ baseURL: '/api' })

export const getToken = () => localStorage.getItem('cg_token')

api.interceptors.request.use((config) => {
  const t = getToken()
  if (t) config.headers.Authorization = `Bearer ${t}`
  return config
})

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && !err.config.url.includes('/auth/login')) {
      localStorage.removeItem('cg_token')
      localStorage.removeItem('cg_user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  },
)

export const errMsg = (e) => {
  const d = e?.response?.data?.detail
  if (Array.isArray(d)) return d.map((x) => `${x.loc?.slice(-1)[0]}: ${x.msg}`).join('; ')
  return d || e?.message || 'Request failed'
}

/** URLs for <img> tags, which cannot send headers. */
export const evidenceUrl = (rel) => `/api/evidence/${rel}?token=${getToken()}`
export const streamUrl = (id) => `/api/cameras/${id}/stream?token=${getToken()}`
