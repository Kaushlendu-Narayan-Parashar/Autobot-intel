import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Server, CheckCircle, XCircle, Globe, Zap, ExternalLink } from 'lucide-react'
import api from '../api'
import './Providers.css'

const item = { hidden: { opacity: 0, y: 20 }, show: { opacity: 1, y: 0 } }

function Providers() {
  const [data, setData] = useState({ providers: [], fallback_chain: '', configured: [] })
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.providers().then(setData).catch(console.error).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="page-loading"><div className="spinner" /><p>Loading providers...</p></div>

  return (
    <motion.div className="providers-page" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Providers</h1>
          <p className="page-subtitle">
            Fallback chain: <code>{data.fallback_chain}</code>
          </p>
        </div>
      </div>

      {/* Fallback Chain Visualization */}
      <div className="chain-visual glass">
        <h3 className="chain-title"><Zap size={16} /> Fallback Chain Order</h3>
        <div className="chain-flow">
          {data.fallback_chain.split(',').map((name, i, arr) => {
            const provider = data.providers.find(p => p.name === name.trim())
            return (
              <div key={name} className="chain-node-group">
                <motion.div
                  className={`chain-node ${provider?.available ? 'active' : 'inactive'}`}
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  transition={{ delay: i * 0.1, type: 'spring' }}
                >
                  {provider?.available ? <CheckCircle size={16} /> : <XCircle size={16} />}
                  <span>{provider?.display_name || name}</span>
                </motion.div>
                {i < arr.length - 1 && <div className="chain-arrow">→</div>}
              </div>
            )
          })}
        </div>
        <p className="chain-desc">If the first provider fails, the system automatically tries the next one in the chain.</p>
      </div>

      {/* Provider Detail Cards */}
      <div className="provider-details-grid">
        {data.providers.map((p, i) => (
          <motion.div
            key={p.name}
            className={`provider-detail glass ${p.available ? '' : 'dimmed'}`}
            variants={item}
            initial="hidden"
            animate="show"
            transition={{ delay: i * 0.08 }}
            whileHover={{ y: -4 }}
          >
            <div className="pd-header">
              <div className="pd-name-row">
                <span className={`provider-dot ${p.available ? 'online' : 'offline'}`} />
                <h3>{p.display_name}</h3>
              </div>
              <div className="pd-badges">
                {p.available && <span className="badge badge-online">CONNECTED</span>}
                {!p.available && <span className="badge badge-offline">NOT CONFIGURED</span>}
                {p.is_free && <span className="badge badge-free">FREE TIER</span>}
                {p.is_local && <span className="badge badge-local">LOCAL</span>}
              </div>
            </div>

            <p className="pd-description">{p.description}</p>

            <div className="pd-section">
              <span className="pd-section-label">Available Models</span>
              <div className="pd-models">
                {p.models.map(m => <span key={m} className="model-tag">{m}</span>)}
              </div>
            </div>

            {p.website && (
              <a href={p.website} target="_blank" rel="noopener" className="pd-link">
                <ExternalLink size={12} />
                {p.requires_api_key ? 'Get API Key' : 'Learn More'}
              </a>
            )}
          </motion.div>
        ))}
      </div>
    </motion.div>
  )
}

export default Providers
