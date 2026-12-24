import { useEffect, useState } from 'react'
import { Bar } from 'react-chartjs-2'
import { Link } from 'react-router-dom'
import IncidentDetail from '../components/IncidentDetail'
import { SeverityBadge, StatCard, StatusBadge, Empty } from '../components/ui'
import { api } from '../lib/api'
import { useAlerts } from '../lib/alerts'
import { CAM_STATUS, RULES, ago } from '../lib/format'

export default function Dashboard() {
  const { version, camStatus } = useAlerts()
  const [sum, setSum] = useState(null)
  const [open, setOpen] = useState([])
  const [cams, setCams] = useState([])
  const [sel, setSel] = useState(null)

  useEffect(() => {
    api.get('/analytics/summary?days=1').then((r) => setSum(r.data))
    api.get('/incidents?status=open&limit=12').then((r) => setOpen(r.data))
  }, [version])
  useEffect(() => {
    const load = () => api.get('/cameras').then((r) => setCams(r.data))
    load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [])

  const camState = (c) => camStatus[c.id]?.status || c.status
  const prec = sum?.overall_precision

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Security overview</h1>
          <p className="text-sm text-slate-400">Last 24 hours · alerts update live</p>
        </div>
        <Link to="/incidents" className="btn-ghost">All incidents →</Link>
      </header>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Open alerts" value={sum?.open} accent={sum?.open ? 'text-red-400' : 'text-slate-100'} hint="Waiting for a human decision" />
        <StatCard label="Alerts today" value={sum?.total} hint={sum ? `${sum.by_severity.critical || 0} critical · ${sum.by_severity.high || 0} high` : ''} />
        <StatCard label="Cameras online" value={sum ? `${sum.cameras.running}/${sum.cameras.total}` : null} accent={sum?.cameras.offline ? 'text-amber-300' : 'text-emerald-400'} hint={sum?.cameras.offline ? `${sum.cameras.offline} offline` : 'All analysed feeds healthy'} />
        <StatCard label="Alert precision" value={prec == null ? '—' : `${Math.round(prec * 100)}%`} hint={sum?.reviewed ? `From ${sum.reviewed} reviewed alerts` : 'Review alerts to measure accuracy'} />
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <section className="card p-4 xl:col-span-2">
          <h2 className="mb-3 font-semibold">Needs attention</h2>
          {open.length === 0 ? (
            <Empty>No open alerts. Quiet campus.</Empty>
          ) : (
            <ul className="divide-y divide-slate-800">
              {open.map((i) => (
                <li key={i.id}>
                  <button onClick={() => setSel(i.id)} className="flex w-full items-center gap-3 px-1 py-3 text-left hover:bg-slate-800/40">
                    <SeverityBadge s={i.severity} />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium">{i.title}</div>
                      <div className="text-xs text-slate-500">{i.camera_name} · {RULES[i.rule]}{i.occurrences > 1 ? ` · ×${i.occurrences}` : ''}</div>
                    </div>
                    <StatusBadge s={i.status} />
                    <span className="w-16 text-right text-xs text-slate-500">{ago(i.started_at)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card p-4">
          <h2 className="mb-3 font-semibold">Camera health</h2>
          {cams.length === 0 ? (
            <Empty><Link className="text-red-400 hover:underline" to="/cameras">Add your first camera</Link></Empty>
          ) : (
            <ul className="space-y-2">
              {cams.map((c) => (
                <li key={c.id}>
                  <Link to={`/cameras/${c.id}`} className="flex items-center gap-3 rounded-lg px-2 py-2 hover:bg-slate-800/50">
                    <span className={`h-2.5 w-2.5 rounded-full ${CAM_STATUS[camState(c)]}`} />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm">{c.name}</div>
                      <div className="text-xs text-slate-500">{c.location || c.source_type} · {c.zone_count} zone(s)</div>
                    </div>
                    <span className="text-xs capitalize text-slate-400">{camState(c)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card p-4">
        <h2 className="mb-3 font-semibold">Alerts by hour (today)</h2>
        <div className="h-48">
          {sum && (
            <Bar
              data={{ labels: [...Array(24).keys()].map((h) => `${h}:00`), datasets: [{ data: sum.by_hour, backgroundColor: '#ef4444', borderRadius: 3 }] }}
              options={{ maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }}
            />
          )}
        </div>
      </section>

      {sel && <IncidentDetail id={sel} onClose={() => setSel(null)} />}
    </div>
  )
}
