import { useEffect, useState } from 'react'

interface Recommendation {
  id: number
  ticker: string
  created_at: string
  stance: 'BUY' | 'HOLD' | 'SELL'
  confidence: number
  position_size_pct: number
  price_at_recommendation: number
}

const stanceColor = { BUY: '#22c55e', HOLD: '#f59e0b', SELL: '#ef4444' }

export default function Dashboard() {
  const [recs, setRecs] = useState<Recommendation[]>([])
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    fetch('/api/recommendations')
      .then(r => r.json())
      .then(data => { setRecs(data); setLoading(false) })
      .catch(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  if (loading) return <p className="muted">Loading recommendations...</p>
  if (recs.length === 0) return (
    <div>
      <h1>Dashboard</h1>
      <p className="muted">No recommendations yet. Go to Committee to run your first analysis.</p>
      <button className="btn" onClick={load} style={{ marginTop: '1rem' }}>Refresh</button>
    </div>
  )

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        <h1>Dashboard</h1>
        <button className="btn" onClick={load} style={{ marginBottom: '0.25rem' }}>Refresh</button>
      </div>
      <p className="muted">{recs.length} recommendation{recs.length !== 1 ? 's' : ''} logged</p>
      <table className="table">
        <thead>
          <tr>
            <th>Ticker</th>
            <th>Date</th>
            <th>Stance</th>
            <th>Confidence</th>
            <th>Position</th>
            <th>Entry Price</th>
          </tr>
        </thead>
        <tbody>
          {recs.map(r => (
            <tr key={r.id}>
              <td><strong>{r.ticker}</strong></td>
              <td className="muted">{new Date(r.created_at).toLocaleDateString()}</td>
              <td>
                <span className="badge" style={{ background: stanceColor[r.stance] }}>
                  {r.stance}
                </span>
              </td>
              <td>{r.confidence}%</td>
              <td>{r.position_size_pct}%</td>
              <td>${r.price_at_recommendation?.toFixed(2) ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
