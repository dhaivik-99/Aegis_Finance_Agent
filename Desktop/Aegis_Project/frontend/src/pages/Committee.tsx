import { useState } from 'react'

interface AgentVote {
  agent_name: string
  stance: 'BUY' | 'HOLD' | 'SELL'
  confidence: number
  reasoning: string
  key_factors: string[]
}

interface Result {
  ticker: string
  stance: 'BUY' | 'HOLD' | 'SELL'
  confidence: number
  position_size_pct: number
  synthesis: string
  agent_votes: AgentVote[]
  recommendation_id: number
  price_at_recommendation: number
}

const stanceColor = { BUY: '#22c55e', HOLD: '#f59e0b', SELL: '#ef4444' }

export default function Committee() {
  const [ticker, setTicker] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function runAnalysis() {
    if (!ticker.trim()) return
    setLoading(true)
    setResult(null)
    setError(null)
    try {
      const res = await fetch(`/api/analyze/${ticker.trim().toUpperCase()}`)
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Analysis failed')
      }
      setResult(await res.json())
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <h1>Investment Committee</h1>
      <p className="muted">Enter a ticker to run all 4 agents and get a consensus recommendation.</p>

      <div className="input-row">
        <input
          className="ticker-input"
          value={ticker}
          onChange={e => setTicker(e.target.value.toUpperCase())}
          onKeyDown={e => e.key === 'Enter' && runAnalysis()}
          placeholder="e.g. NVDA"
          disabled={loading}
        />
        <button className="btn-primary" onClick={runAnalysis} disabled={loading || !ticker.trim()}>
          {loading ? 'Analyzing...' : 'Run Committee'}
        </button>
      </div>

      {loading && (
        <div className="loading-block">
          <p>Running 4 agents in parallel — this takes ~30 seconds...</p>
          <div className="agent-pending">Equity Analyst</div>
          <div className="agent-pending">Macro Economist</div>
          <div className="agent-pending">Risk Manager</div>
          <div className="agent-pending">Devil's Advocate</div>
          <div className="agent-pending">Portfolio Manager (synthesis)</div>
        </div>
      )}

      {error && <p className="error">{error}</p>}

      {result && (
        <div className="result">
          <div className="consensus-card">
            <div>
              <h2>{result.ticker}</h2>
              <p className="muted">Entry: ${result.price_at_recommendation?.toFixed(2)}</p>
            </div>
            <div className="consensus-right">
              <span className="badge large" style={{ background: stanceColor[result.stance] }}>
                {result.stance}
              </span>
              <div className="meta">{result.confidence}% confidence · {result.position_size_pct}% position</div>
            </div>
          </div>

          <div className="synthesis-box">
            <h3>Portfolio Manager Synthesis</h3>
            <p>{result.synthesis}</p>
          </div>

          <h3>Agent Votes</h3>
          <div className="agents-grid">
            {result.agent_votes.map(agent => (
              <div key={agent.agent_name} className="agent-card">
                <div className="agent-header">
                  <strong>{agent.agent_name}</strong>
                  <span className="badge" style={{ background: stanceColor[agent.stance] }}>
                    {agent.stance} {agent.confidence}%
                  </span>
                </div>
                <p className="reasoning">{agent.reasoning}</p>
                <ul className="factors">
                  {agent.key_factors.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
