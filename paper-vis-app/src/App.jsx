import { useState, useEffect } from 'react'
import { LayoutDashboard, Network, Clock, Layers } from 'lucide-react'
import TemporalView from './components/TemporalView'
import TaxonomyView from './components/TaxonomyView'
import NetworkView from './components/NetworkView'
import './App.css'

function App() {
  const [activeTab, setActiveTab] = useState('temporal')
  const [data, setData] = useState({
    temporal: null,
    temporalDetailed: null,
    hierarchy: null,
    network: null
  })

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [temporalRes, temporalDetailedRes, hierarchyRes, networkRes] = await Promise.all([
          fetch('/data/temporal.json'),
          fetch('/data/temporal_detailed.json'),
          fetch('/data/hierarchy.json'),
          fetch('/data/network.json')
        ])

        const temporal = await temporalRes.json()
        const temporalDetailed = await temporalDetailedRes.json()
        const hierarchy = await hierarchyRes.json()
        const network = await networkRes.json()

        setData({ temporal, temporalDetailed, hierarchy, network })
      } catch (error) {
        console.error("Failed to load data:", error)
      }
    }

    fetchData()
  }, [])

  const renderContent = () => {
    switch (activeTab) {
      case 'temporal':
        return <TemporalView data={data.temporal} detailedData={data.temporalDetailed} hierarchyData={data.hierarchy} />
      case 'taxonomy':
        return <TaxonomyView data={data.hierarchy} />
      case 'network':
        return <NetworkView data={data.network} />
      default:
        return <TemporalView data={data.temporal} />
    }
  }

  return (
    <div className="app-container">
      <header className="app-header">
        <h1>Visualization Paper Analysis</h1>
        <nav className="app-nav">
          <button
            className={activeTab === 'temporal' ? 'active' : ''}
            onClick={() => setActiveTab('temporal')}
          >
            <Clock size={18} /> Temporal
          </button>
          <button
            className={activeTab === 'taxonomy' ? 'active' : ''}
            onClick={() => setActiveTab('taxonomy')}
          >
            <Layers size={18} /> Taxonomy
          </button>
          <button
            className={activeTab === 'network' ? 'active' : ''}
            onClick={() => setActiveTab('network')}
          >
            <Network size={18} /> Network
          </button>
        </nav>
      </header>
      <main className="app-content">
        {data.temporal ? renderContent() : <div className="loading">Loading data...</div>}
      </main>
    </div>
  )
}

export default App
