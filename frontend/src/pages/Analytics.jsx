import { useEffect, useState } from 'react'
import { Bar, Doughnut, Line } from 'react-chartjs-2'
import { StatCard } from '../components/ui'
import { api } from '../lib/api'
import { useAlerts } from '../lib/alerts'
import { RULES } from '../lib/format'

const RULE_COLORS = { intrusion: '#ef4444', after_hours: '#f97316', loitering: '#f59e0b', crowding: '#3b82f6', tamper: '#a855f7', offline: '#64748b', vehicle_intrusion: '#eab308', unattended_object: '#ec4899', running: '#14b8a6' }
const SEV_COLORS = { critical: '#dc2626', high: '#f97316', medium: '#f59e0b', low: '#64748b' }
const noLegend = { maintainAspectRatio: false, plugins: { legend: { display: false } } }

export default function Analytics() {
  const { version } = useAlerts()
  const [days, setDays] = useState(7)
  const [s, setS] = useState(null)
  useEffect(() => { api.get(`/analytics/summary?days=${days}`).then((r) => setS(r.data)) }, [days, version])
  if (!s) return <div className="text-slate-400">Loading…</div>

  const rules = Object.keys(s.by_rule)
  const precRules = Object.keys(s.precision)
  const fmtAck = (x) => (x == null ? '—' : x < 120 ? `${Math.round(x)}s` : `${Math.round(x / 60)}m`)

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Analytics</h1>
          <p className="text-sm text-slate-400">Where alerts come from, and how often the AI was right according to your reviewers.</p>
        </div>
        <select className="input w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Period">
          {[1, 7, 30, 90].map((d) => <option key={d} value={d}>Last {d} days</option>)}
        </select>
      </header>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Total alerts" value={s.total} />
        <StatCard label="Reviewed" value={s.reviewed} hint="confirmed or rejected by a person" />
        <StatCard label="Precision" value={s.overall_precision == null ? '—' : `${Math.round(s.overall_precision * 100)}%`} hint="confirmed ÷ reviewed" />
        <StatCard label="Mean time to acknowledge" value={fmtAck(s.mean_ack_seconds)} />
      </div>

      {s.suggestions.length > 0 && (
        <section className="card border-amber-500/30 bg-amber-500/5 p-4">
          <h2 className="mb-2 font-semibold text-amber-300">Tuning suggestions from reviewer feedback</h2>
          <ul className="list-inside list-disc space-y-1 text-sm text-slate-300">{s.suggestions.map((x, i) => <li key={i}>{x}</li>)}</ul>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="card p-4 lg:col-span-2">
          <h2 className="mb-3 font-semibold">Alerts per day</h2>
          <div className="h-60">
            <Line data={{ labels: Object.keys(s.by_day).map((d) => d.slice(5)), datasets: [{ data: Object.values(s.by_day), borderColor: '#ef4444', backgroundColor: 'rgba(239,68,68,.15)', fill: true, tension: 0.3 }] }}
              options={{ ...noLegend, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }} />
          </div>
        </section>
        <section className="card p-4">
          <h2 className="mb-3 font-semibold">By rule</h2>
          <div className="h-60">
            {rules.length ? (
              <Doughnut data={{ labels: rules.map((r) => RULES[r]), datasets: [{ data: rules.map((r) => s.by_rule[r]), backgroundColor: rules.map((r) => RULE_COLORS[r]), borderWidth: 0 }] }}
                options={{ maintainAspectRatio: false, plugins: { legend: { position: 'bottom', labels: { boxWidth: 10 } } } }} />
            ) : <p className="text-sm text-slate-500">No data.</p>}
          </div>
        </section>
        <section className="card p-4">
          <h2 className="mb-3 font-semibold">By severity</h2>
          <div className="h-56">
            <Bar data={{ labels: Object.keys(SEV_COLORS), datasets: [{ data: Object.keys(SEV_COLORS).map((k) => s.by_severity[k] || 0), backgroundColor: Object.values(SEV_COLORS), borderRadius: 4 }] }}
              options={{ ...noLegend, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }} />
          </div>
        </section>
        <section className="card p-4">
          <h2 className="mb-3 font-semibold">Time of day</h2>
          <div className="h-56">
            <Bar data={{ labels: [...Array(24).keys()].map(String), datasets: [{ data: s.by_hour, backgroundColor: '#ef4444', borderRadius: 2 }] }}
              options={{ ...noLegend, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }} />
          </div>
        </section>
        <section className="card p-4">
          <h2 className="mb-3 font-semibold">Precision by rule</h2>
          {precRules.length ? (
            <ul className="space-y-3 text-sm">
              {precRules.map((r) => {
                const p = s.precision[r]
                return (
                  <li key={r}>
                    <div className="mb-1 flex justify-between"><span>{RULES[r]}</span><span className="tabular-nums text-slate-400">{p.confirmed}/{p.reviewed} · {Math.round(p.precision * 100)}%</span></div>
                    <div className="h-2 rounded bg-slate-800"><div className="h-2 rounded bg-emerald-500" style={{ width: `${p.precision * 100}%` }} /></div>
                  </li>
                )
              })}
            </ul>
          ) : <p className="text-sm text-slate-500">Confirm or reject alerts on the Incidents page to measure how accurate each rule is on your campus.</p>}
        </section>
      </div>
    </div>
  )
}
