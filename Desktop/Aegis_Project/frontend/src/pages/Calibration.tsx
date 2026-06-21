import { useEffect, useState } from 'react'

interface Bucket {
  bucket_label: string
  confidence_min: number
  confidence_max: number
  total: number
  correct: number
  hit_rate: number | null
}

export default function Calibration() {
  const [data, setData] = useState<Bucket[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/api/calibration')
      .then(r => r.json())
      .then(d => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  const withData = data.filter(b => b.total > 0)

  return (
    <div>
      <h1>Calibration</h1>
      <p className="muted">
        Are high-confidence calls actually right more often? Each bar shows the actual hit rate
        for predictions in that confidence bucket.
      </p>

      {loading && <p className="muted">Loading...</p>}

      {!loading && withData.length === 0 && (
        <p className="muted">
          No evaluated outcomes yet. Outcomes are recorded after the holding period elapses.
          Run some analyses first, then come back in 30 days.
        </p>
      )}

      {withData.length > 0 && (
        <>
          <div className="chart">
            {data.map(b => {
              const barHeight = b.hit_rate != null ? `${b.hit_rate}%` : '0%'
              const isCalibrated = b.hit_rate != null && Math.abs(b.hit_rate - (b.confidence_min + 5)) < 15
              return (
                <div key={b.bucket_label} className="bar-group">
                  <div className="bar-wrap">
                    <div
                      className="bar"
                      style={{
                        height: barHeight,
                        background: b.hit_rate == null ? '#374151' : isCalibrated ? '#22c55e' : '#f59e0b',
                      }}
                    />
                    <div
                      className="bar ideal"
                      style={{ height: `${b.confidence_min + 5}%` }}
                    />
                  </div>
                  <div className="bar-label">{b.bucket_label}</div>
                  <div className="bar-sublabel">
                    {b.hit_rate != null ? `${b.hit_rate}%` : '—'} ({b.total})
                  </div>
                </div>
              )
            })}
          </div>
          <p className="muted legend">
            Green = well-calibrated · Yellow = miscalibrated · Dotted line = ideal calibration
          </p>

          <table className="table" style={{ marginTop: '2rem' }}>
            <thead>
              <tr>
                <th>Confidence Bucket</th>
                <th>Predictions</th>
                <th>Correct</th>
                <th>Hit Rate</th>
                <th>Target</th>
              </tr>
            </thead>
            <tbody>
              {withData.map(b => (
                <tr key={b.bucket_label}>
                  <td>{b.bucket_label}</td>
                  <td>{b.total}</td>
                  <td>{b.correct}</td>
                  <td>{b.hit_rate != null ? `${b.hit_rate}%` : '—'}</td>
                  <td className="muted">{b.confidence_min + 5}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  )
}
