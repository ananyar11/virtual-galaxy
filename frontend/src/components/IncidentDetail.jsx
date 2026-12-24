import { useEffect, useState } from 'react'
import { api, errMsg, evidenceUrl } from '../lib/api'
import { useAuth } from '../lib/auth'
import { RULES, fmtTime } from '../lib/format'
import { Modal, SeverityBadge, StatusBadge } from './ui'

const NEXT = {
  new: ['acknowledged', 'confirmed', 'false_positive'],
  acknowledged: ['confirmed', 'false_positive', 'resolved'],
  confirmed: ['resolved'],
  false_positive: [],
  resolved: [],
}
const ACTION = {
  acknowledged: ['Acknowledge', 'btn-ghost'],
  confirmed: ['Confirm — real incident', 'btn-primary'],
  false_positive: ['Mark false positive', 'btn-ghost'],
  resolved: ['Resolve', 'btn-ok'],
}

export default function IncidentDetail({ id, onClose, onChange }) {
  const { can } = useAuth()
  const [inc, setInc] = useState(null)
  const [frame, setFrame] = useState(0)
  const [note, setNote] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get(`/incidents/${id}`).then((r) => {
      setInc(r.data)
      setFrame(Math.max(0, r.data.evidence.length - 1))
    }).catch((e) => setErr(errMsg(e)))
  }, [id])

  // flip-book playback of the pre-roll frames
  const [playing, setPlaying] = useState(false)
  useEffect(() => {
    if (!playing || !inc) return
    const t = setInterval(() => setFrame((f) => (f + 1) % inc.evidence.length), 700)
    return () => clearInterval(t)
  }, [playing, inc])

  const review = async (status) => {
    setBusy(true)
    setErr('')
    try {
      const { data } = await api.post(`/incidents/${id}/review`, { status, note })
      setInc(data)
      setNote('')
      onChange?.(data)
    } catch (e) {
      setErr(errMsg(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={inc ? `Incident #${inc.id}` : 'Incident'} onClose={onClose} wide>
      {!inc ? (
        <div className="text-sm text-slate-400">{err || 'Loading…'}</div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-3">
            {inc.evidence.length ? (
              <>
                <img src={evidenceUrl(inc.evidence[frame])} alt="Evidence frame" className="w-full rounded-lg border border-slate-800" />
                <div className="mt-2 flex items-center gap-2">
                  {inc.evidence.length > 1 && (
                    <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setPlaying((p) => !p)}>{playing ? 'Pause' : 'Play sequence'}</button>
                  )}
                  {inc.evidence.map((e, i) => (
                    <button key={e} onClick={() => { setPlaying(false); setFrame(i) }}
                      className={`h-2 flex-1 rounded ${i === frame ? 'bg-red-500' : 'bg-slate-700'}`} aria-label={`Frame ${i + 1}`} />
                  ))}
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  {inc.evidence.length > 1 ? 'Frames ~1s apart leading up to the alert. ' : ''}
                  Faces are blurred in stored evidence when privacy mode is on. Red box = person who triggered the rule; dot = foot point used for zone checks.
                </p>
              </>
            ) : (
              <div className="flex aspect-video items-center justify-center rounded-lg border border-dashed border-slate-700 text-sm text-slate-500">
                {can('viewer') ? 'Your role can see incident details but not footage.' : 'No evidence frames for this incident.'}
              </div>
            )}
          </div>
          <div className="space-y-4 lg:col-span-2">
            <div>
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <SeverityBadge s={inc.severity} /> <StatusBadge s={inc.status} />
                <span className="text-xs text-slate-400">score {inc.score}/100</span>
              </div>
              <h3 className="font-semibold">{inc.title}</h3>
              <dl className="mt-3 grid grid-cols-2 gap-y-1 text-sm">
                <dt className="text-slate-500">Rule</dt><dd>{RULES[inc.rule]}</dd>
                <dt className="text-slate-500">Camera</dt><dd>{inc.camera_name}</dd>
                <dt className="text-slate-500">Zone</dt><dd>{inc.zone_name || '—'}</dd>
                <dt className="text-slate-500">First seen</dt><dd>{fmtTime(inc.started_at)}</dd>
                <dt className="text-slate-500">Last seen</dt><dd>{fmtTime(inc.last_seen_at)}</dd>
                <dt className="text-slate-500">People</dt><dd>{inc.person_count}</dd>
                <dt className="text-slate-500">Occurrences</dt><dd>{inc.occurrences}</dd>
                <dt className="text-slate-500">Detector conf.</dt><dd>{(inc.confidence * 100).toFixed(0)}%</dd>
              </dl>
            </div>
            <div>
              <div className="label">Why this was flagged</div>
              <ul className="space-y-1 text-sm">
                {inc.reasons.map((r, i) => <li key={i} className="flex gap-2"><span className="text-red-400">›</span>{r}</li>)}
              </ul>
            </div>
            {inc.review_note && (
              <div>
                <div className="label">Review notes</div>
                <pre className="whitespace-pre-wrap rounded-lg bg-slate-950 p-2 font-sans text-sm text-slate-300">{inc.review_note}</pre>
              </div>
            )}
            {can('admin', 'operator') && NEXT[inc.status].length > 0 && (
              <div className="space-y-2 border-t border-slate-800 pt-4">
                <textarea className="input" rows={2} placeholder="Note (what you saw, action taken)…" value={note} onChange={(e) => setNote(e.target.value)} />
                <div className="flex flex-wrap gap-2">
                  {NEXT[inc.status].map((s) => (
                    <button key={s} disabled={busy} className={ACTION[s][1]} onClick={() => review(s)}>{ACTION[s][0]}</button>
                  ))}
                </div>
                <p className="text-xs text-slate-500">The AI only raises a flag. A person decides; verdicts feed the accuracy metrics and tuning suggestions.</p>
              </div>
            )}
            {err && <div className="text-sm text-red-400">{err}</div>}
          </div>
        </div>
      )}
    </Modal>
  )
}
