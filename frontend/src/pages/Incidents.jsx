import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import IncidentDetail from '../components/IncidentDetail'
import { Empty, SeverityBadge, StatusBadge } from '../components/ui'
import { api } from '../lib/api'
import { useAlerts } from '../lib/alerts'
import { RULES, STATUS, fmtTime } from '../lib/format'

export default function Incidents() {
  const { version } = useAlerts()
  const [params, setParams] = useSearchParams()
  const [rows, setRows] = useState([])
  const [cams, setCams] = useState([])
  const [f, setF] = useState({ status: 'open', rule: '', severity: '', camera_id: '', days: 7 })
  const sel = params.get('open')

  useEffect(() => {
    api.get('/cameras').then((r) => setCams(r.data))
  }, [])
  useEffect(() => {
    const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== '')).toString()
    api.get(`/incidents?${q}`).then((r) => setRows(r.data))
  }, [f, version])

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const select = (id) => setParams(id ? { open: id } : {})

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-2xl font-semibold">Incidents</h1>
        <p className="text-sm text-slate-400">Every alert is a candidate for review, not a verdict. Confirm or reject it so the system learns where it is wrong.</p>
      </header>

      <div className="card flex flex-wrap gap-3 p-3">
        <select className="input w-auto" value={f.status} onChange={set('status')} aria-label="Status">
          <option value="open">Open (new + acknowledged)</option>
          <option value="">All statuses</option>
          {Object.entries(STATUS).map(([k, [l]]) => <option key={k} value={k}>{l}</option>)}
        </select>
        <select className="input w-auto" value={f.rule} onChange={set('rule')} aria-label="Rule">
          <option value="">All rules</option>
          {Object.entries(RULES).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
        <select className="input w-auto" value={f.severity} onChange={set('severity')} aria-label="Severity">
          <option value="">All severities</option>
          {['critical', 'high', 'medium', 'low'].map((s) => <option key={s} value={s} className="capitalize">{s}</option>)}
        </select>
        <select className="input w-auto" value={f.camera_id} onChange={set('camera_id')} aria-label="Camera">
          <option value="">All cameras</option>
          {cams.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select className="input w-auto" value={f.days} onChange={set('days')} aria-label="Period">
          {[1, 7, 30, 90].map((d) => <option key={d} value={d}>Last {d} day{d > 1 ? 's' : ''}</option>)}
        </select>
        <span className="ml-auto self-center text-sm text-slate-400">{rows.length} result(s)</span>
      </div>

      {rows.length === 0 ? (
        <Empty>No incidents match these filters.</Empty>
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full">
            <thead className="border-b border-slate-800">
              <tr><th className="th">#</th><th className="th">Severity</th><th className="th">Incident</th><th className="th">Camera / zone</th><th className="th">Score</th><th className="th">Started</th><th className="th">Status</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {rows.map((i) => (
                <tr key={i.id} onClick={() => select(i.id)} className="cursor-pointer hover:bg-slate-800/40">
                  <td className="td text-slate-500">{i.id}</td>
                  <td className="td"><SeverityBadge s={i.severity} /></td>
                  <td className="td">
                    <div className="font-medium">{RULES[i.rule]}{i.occurrences > 1 && <span className="ml-2 text-xs text-slate-500">×{i.occurrences}</span>}</div>
                    <div className="max-w-md truncate text-xs text-slate-500">{i.reasons[0]}</div>
                  </td>
                  <td className="td">{i.camera_name}<div className="text-xs text-slate-500">{i.zone_name || '—'}</div></td>
                  <td className="td tabular-nums">{i.score}</td>
                  <td className="td whitespace-nowrap text-slate-400">{fmtTime(i.started_at)}</td>
                  <td className="td"><StatusBadge s={i.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {sel && <IncidentDetail id={sel} onClose={() => select(null)} onChange={(d) => setRows((r) => r.map((x) => (x.id === d.id ? d : x)))} />}
    </div>
  )
}
