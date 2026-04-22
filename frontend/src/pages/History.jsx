import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { CheckCircle, XCircle, Activity, Clock, Search, RefreshCw } from 'lucide-react'
import api from '../api'
import './History.css'

function History() {
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const navigate = useNavigate()

  async function loadTasks() {
    setLoading(true)
    try {
      const res = await api.listTasks()
      setTasks(res.tasks || [])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadTasks() }, [])

  const filtered = tasks.filter(t => {
    if (filter !== 'all' && t.status !== filter) return false
    if (search && !t.task_id.toLowerCase().includes(search.toLowerCase())) return false
    return true
  })

  const statusIcon = (status) => {
    switch(status) {
      case 'success': return <CheckCircle size={14} />
      case 'running': return <Activity size={14} />
      case 'failed': case 'error': return <XCircle size={14} />
      default: return <Clock size={14} />
    }
  }

  return (
    <motion.div className="history-page" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Task History</h1>
          <p className="page-subtitle">{tasks.length} total tasks</p>
        </div>
        <button className="btn btn-ghost" onClick={loadTasks}>
          <RefreshCw size={14} className={loading ? 'spinning' : ''} />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="history-filters glass">
        <div className="search-box">
          <Search size={16} />
          <input
            type="text"
            placeholder="Search tasks..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="filter-tabs">
          {['all', 'running', 'success', 'failed', 'queued'].map(f => (
            <button
              key={f}
              className={`filter-tab ${filter === f ? 'active' : ''}`}
              onClick={() => setFilter(f)}
            >
              {f === 'all' ? 'All' : f.charAt(0).toUpperCase() + f.slice(1)}
              {f !== 'all' && (
                <span className="filter-count">
                  {tasks.filter(t => t.status === f).length}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Results */}
      {loading ? (
        <div className="page-loading"><div className="spinner" /><p>Loading...</p></div>
      ) : filtered.length === 0 ? (
        <div className="empty-state glass">
          <Search size={36} className="empty-icon" />
          <h3>No tasks found</h3>
          <p>{search ? 'Try a different search' : 'Submit a task to get started'}</p>
        </div>
      ) : (
        <div className="tasks-table glass">
          <table>
            <thead>
              <tr>
                <th>Task ID</th>
                <th>Status</th>
                <th>Started</th>
                <th>Completed</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(t => (
                <motion.tr
                  key={t.task_id}
                  onClick={() => navigate(`/task/${t.task_id}`)}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  whileHover={{ background: 'var(--bg-glass-hover)' }}
                >
                  <td><code>{t.task_id}</code></td>
                  <td>
                    <span className={`status-badge status-${t.status}`}>
                      {statusIcon(t.status)}
                      {t.status}
                    </span>
                  </td>
                  <td className="text-muted">{t.started_at || '—'}</td>
                  <td className="text-muted">{t.completed_at || '—'}</td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </motion.div>
  )
}

export default History
