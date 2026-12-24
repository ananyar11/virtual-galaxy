export const RULES = {
  intrusion: 'Restricted-zone intrusion',
  after_hours: 'After-hours presence',
  loitering: 'Loitering',
  crowding: 'Unusual gathering',
  tamper: 'Camera tamper',
  offline: 'Camera offline',
  vehicle_intrusion: 'Vehicle in no-vehicle zone',
  unattended_object: 'Unattended object',
  running: 'Running',
}

export const SEVERITY = {
  critical: 'bg-red-600 text-white',
  high: 'bg-orange-500/20 text-orange-300 ring-1 ring-orange-500/40',
  medium: 'bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30',
  low: 'bg-slate-700/50 text-slate-300 ring-1 ring-slate-600',
}

export const STATUS = {
  new: ['New', 'bg-red-500/15 text-red-300 ring-1 ring-red-500/30'],
  acknowledged: ['Acknowledged', 'bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30'],
  confirmed: ['Confirmed', 'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30'],
  false_positive: ['False positive', 'bg-slate-600/40 text-slate-300 ring-1 ring-slate-500'],
  resolved: ['Resolved', 'bg-slate-800 text-slate-400 ring-1 ring-slate-700'],
}

export const CAM_STATUS = {
  running: 'bg-emerald-500',
  stopped: 'bg-slate-500',
  offline: 'bg-red-500',
  error: 'bg-red-500',
}

// backend stores naive UTC
export const toDate = (s) => (s ? new Date(/[zZ]|[+-]\d\d:\d\d$/.test(s) ? s : s + 'Z') : null)

export const fmtTime = (s) =>
  s ? toDate(s).toLocaleString(undefined, { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '—'

export function ago(s) {
  if (!s) return '—'
  const sec = Math.max(0, (Date.now() - toDate(s).getTime()) / 1000)
  if (sec < 60) return `${Math.floor(sec)}s ago`
  if (sec < 3600) return `${Math.floor(sec / 60)}m ago`
  if (sec < 86400) return `${Math.floor(sec / 3600)}h ago`
  return `${Math.floor(sec / 86400)}d ago`
}

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
