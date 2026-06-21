import { useState } from 'react'
import Dashboard from './pages/Dashboard'
import Committee from './pages/Committee'
import Calibration from './pages/Calibration'
import './App.css'

type Page = 'dashboard' | 'committee' | 'calibration'

export default function App() {
  const [page, setPage] = useState<Page>('dashboard')

  return (
    <div className="app">
      <nav className="nav">
        <span className="nav-brand">Aegis</span>
        <div className="nav-links">
          <button className={page === 'dashboard' ? 'active' : ''} onClick={() => setPage('dashboard')}>Dashboard</button>
          <button className={page === 'committee' ? 'active' : ''} onClick={() => setPage('committee')}>Committee</button>
          <button className={page === 'calibration' ? 'active' : ''} onClick={() => setPage('calibration')}>Calibration</button>
        </div>
      </nav>
      <main className="main">
        {page === 'dashboard' && <Dashboard />}
        {page === 'committee' && <Committee />}
        {page === 'calibration' && <Calibration />}
      </main>
    </div>
  )
}
