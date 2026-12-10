import { useEffect, useState } from 'react'
import { boardStreamUrl, currentToken } from '../api'

const COUNTERS = [1, 2]

export default function Board() {
  const [tokens, setTokens] = useState<Record<number, number | null>>({})
  const [connected, setConnected] = useState(false)

  const refresh = async () => {
    const rows = await Promise.all(COUNTERS.map((c) => currentToken(c)))
    setTokens(Object.fromEntries(rows.map((r) => [r.counter_id, r.number])))
  }

  useEffect(() => {
    refresh()
    const source = new EventSource(boardStreamUrl)
    source.onopen = () => {
      setConnected(true)
      // After a dropped connection we may have missed events: fetch the current state again.
      refresh()
    }
    source.addEventListener('token', (e) => {
      const { counter_id, number } = JSON.parse((e as MessageEvent).data)
      setTokens((t) => ({ ...t, [counter_id]: number }))
    })
    source.onerror = () => {
      // EventSource reconnects on its own (server sent retry: 3000); just show the state.
      setConnected(false)
    }
    return () => source.close()
  }, [])

  return (
    <main>
      <h1>Now serving</h1>
      {!connected && <p className="warn">Reconnecting…</p>}
      {COUNTERS.map((c) => (
        <section key={c}>
          <h2>Counter {c}</h2>
          <p className="token">{tokens[c] ?? '—'}</p>
        </section>
      ))}
    </main>
  )
}
