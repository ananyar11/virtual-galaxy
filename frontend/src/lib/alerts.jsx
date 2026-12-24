import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { getToken } from './api'

const AlertsCtx = createContext(null)

/** One WebSocket per tab: live incident feed, camera status, toasts. Reconnects with backoff. */
export function AlertsProvider({ children }) {
  const [connected, setConnected] = useState(false)
  const [feed, setFeed] = useState([]) // latest incidents pushed live
  const [toasts, setToasts] = useState([])
  const [camStatus, setCamStatus] = useState({})
  const [version, setVersion] = useState(0) // bump -> pages refetch
  const listeners = useRef(new Set())

  const dismiss = useCallback((id) => setToasts((t) => t.filter((x) => x.key !== id)), [])

  useEffect(() => {
    let ws, timer, ping, delay = 1000, alive = true
    const connect = () => {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${proto}://${location.host}/api/ws/alerts?token=${getToken()}`)
      ws.onopen = () => {
        setConnected(true)
        delay = 1000
        ping = setInterval(() => ws.readyState === 1 && ws.send('ping'), 20000)
      }
      ws.onclose = () => {
        setConnected(false)
        clearInterval(ping)
        if (alive) timer = setTimeout(connect, (delay = Math.min(delay * 2, 15000)))
      }
      ws.onmessage = (m) => {
        const { type, data } = JSON.parse(m.data)
        if (type === 'incident_created') {
          setFeed((f) => [data, ...f.filter((x) => x.id !== data.id)].slice(0, 50))
          const key = `${data.id}-${Date.now()}`
          setToasts((t) => [{ key, ...data }, ...t].slice(0, 4))
          setTimeout(() => dismiss(key), 8000)
          if (['high', 'critical'].includes(data.severity)) beep()
        } else if (type === 'incident_updated') {
          setFeed((f) => f.map((x) => (x.id === data.id ? data : x)))
        } else if (type === 'camera_status') {
          setCamStatus((s) => ({ ...s, [data.camera_id]: data }))
        }
        if (type.startsWith('incident')) setVersion((v) => v + 1)
        listeners.current.forEach((fn) => fn(type, data))
      }
    }
    connect()
    return () => {
      alive = false
      clearTimeout(timer)
      clearInterval(ping)
      ws?.close()
    }
  }, [dismiss])

  return (
    <AlertsCtx.Provider value={{ connected, feed, toasts, dismiss, camStatus, version }}>{children}</AlertsCtx.Provider>
  )
}

function beep() {
  try {
    const ctx = new AudioContext()
    const o = ctx.createOscillator()
    const g = ctx.createGain()
    o.frequency.value = 880
    g.gain.value = 0.05
    o.connect(g).connect(ctx.destination)
    o.start()
    o.stop(ctx.currentTime + 0.25)
  } catch {
    /* audio blocked until user interacts - fine */
  }
}

export const useAlerts = () => useContext(AlertsCtx)
