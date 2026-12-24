import { Link } from 'react-router-dom'
import { useAlerts } from '../lib/alerts'
import { RULES, SEVERITY, STATUS, ago } from '../lib/format'

export const SeverityBadge = ({ s }) => (
  <span className={`rounded-md px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${SEVERITY[s]}`}>{s}</span>
)

export const StatusBadge = ({ s }) => {
  const [label, cls] = STATUS[s] || [s, '']
  return <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${cls}`}>{label}</span>
}

export const StatCard = ({ label, value, hint, accent = 'text-slate-100' }) => (
  <div className="card p-4">
    <div className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</div>
    <div className={`mt-1 text-3xl font-semibold tabular-nums ${accent}`}>{value ?? '—'}</div>
    {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
  </div>
)

export function Modal({ title, onClose, children, wide }) {
  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/70 p-4 pt-16" onClick={onClose}>
      <div className={`card w-full ${wide ? 'max-w-5xl' : 'max-w-lg'} bg-slate-900 p-5`} onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button className="text-slate-400 hover:text-white" onClick={onClose} aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Empty({ children }) {
  return <div className="rounded-lg border border-dashed border-slate-700 p-8 text-center text-sm text-slate-500">{children}</div>
}

export function Toasts() {
  const { toasts, dismiss } = useAlerts()
  return (
    <div className="fixed bottom-4 right-4 z-50 flex w-96 flex-col gap-2">
      {toasts.map((t) => (
        <div key={t.key} className="card border-l-4 border-l-red-500 bg-slate-900 p-3 shadow-2xl shadow-black/50">
          <div className="flex items-start justify-between gap-2">
            <Link to={`/incidents?open=${t.id}`} onClick={() => dismiss(t.key)} className="text-sm font-semibold hover:underline">
              {t.title}
            </Link>
            <button onClick={() => dismiss(t.key)} className="text-slate-500 hover:text-white">✕</button>
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
            <SeverityBadge s={t.severity} /> {t.camera_name} · {RULES[t.rule]} · {ago(t.started_at)}
          </div>
        </div>
      ))}
    </div>
  )
}
