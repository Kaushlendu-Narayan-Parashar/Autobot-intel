import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Activity, CheckCircle, XCircle, Clock, Zap, Globe, Cpu, TrendingUp
} from 'lucide-react'
import api from '../api'
import './Dashboard.css'

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.08 } },
}
const item = {
  hidden: { opacity: 0, y: 20 },
  show: { opacity: 1, y: 0, transition: { duration: 0.4 } },
}

function Dashboard() {
  const [health, setHealth] = useState(null)
  const [providers, setProviders] = useState([])
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    async function load() {
      try {
        const [h, p, t] = await Promise.allSettled([
          api.health(),
          api.providers(),
          api.listTasks(),
        ])
        if (h.status === 'fulfilled') setHealth(h.value)
        if (p.status === 'fulfilled') setProviders(p.value.providers || [])
        if (t.status === 'fulfilled') setTasks(t.value.tasks || [])
      } catch (e) {
        console.error(e)
      } finally {
        setLoading(false)
      }
    }
    load()
    const interval = setInterval(load, 5000)
    return () => clearInterval(interval)
  }, [])

  const activeProviders = providers.filter(p => p.available).length
  const totalTasks = tasks.length
  const successTasks = tasks.filter(t => t.status === 'success').length
  const runningTasks = tasks.filter(t => t.status === 'running').length

  const stats = [
    {
      label: 'System Status',
      value: health?.status === 'healthy' ? 'Online' : 'Connecting...',
      icon: Activity,
      color: health?.status === 'healthy' ? 'var(--success)' : 'var(--warning)',
      bgColor: health?.status === 'healthy' ? 'var(--success-bg)' : 'var(--warning-bg)',
    },
    {
      label: 'AI Providers',
      value: `${activeProviders}/${providers.length}`,
      icon: Cpu,
      color: 'var(--accent-primary)',
      bgColor: 'rgba(99, 102, 241, 0.1)',
    },
    {
      label: 'Tasks Completed',
      value: String(successTasks),
      icon: CheckCircle,
      color: 'var(--success)',
      bgColor: 'var(--success-bg)',
    },
    {
      label: 'Active Now',
      value: String(runningTasks),
      icon: Zap,
      color: 'var(--warning)',
      bgColor: 'var(--warning-bg)',
    },
  ]

  if (loading) {
    return (
      <div className="page-loading">
        <div className="spinner" />
        <p>Loading dashboard...</p>
      </div>
    )
  }

  return (
    <motion.div className="dashboard" variants={container} initial="hidden" animate="show">
      {/* Header */}
      <motion.div className="page-header" variants={item}>
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-subtitle">Real-time overview of your AI agent system</p>
        </div>
        <motion.button
          className="btn btn-primary"
          onClick={() => navigate('/new')}
          whileHover={{ scale: 1.03 }}
          whileTap={{ scale: 0.97 }}
        >
          <Zap size={16} />
          New Task
        </motion.button>
      </motion.div>

      {/* Stats Grid */}
      <motion.div className="stats-grid" variants={item}>
        {stats.map((stat, i) => (
          <motion.div
            key={stat.label}
            className="stat-card glass"
            variants={item}
            whileHover={{ y: -4, boxShadow: 'var(--shadow-lg)' }}
          >
            <div className="stat-icon" style={{ background: stat.bgColor, color: stat.color }}>
              <stat.icon size={20} />
            </div>
            <div className="stat-info">
              <span className="stat-value">{stat.value}</span>
              <span className="stat-label">{stat.label}</span>
            </div>
          </motion.div>
        ))}
      </motion.div>

      {/* Provider Status Cards */}
      <motion.div variants={item}>
        <h2 className="section-title">AI Provider Status</h2>
        <div className="provider-grid">
          {providers.map((p, i) => (
            <motion.div
              key={p.name}
              className={`provider-card glass ${p.available ? 'available' : 'unavailable'}`}
              variants={item}
              whileHover={{ y: -2 }}
            >
              <div className="provider-header">
                <span className={`provider-dot ${p.available ? 'online' : 'offline'}`} />
                <span className="provider-name">{p.display_name}</span>
                {p.is_free && <span className="badge badge-free">FREE</span>}
                {p.is_local && <span className="badge badge-local">LOCAL</span>}
              </div>
              <p className="provider-desc">{p.description}</p>
              <div className="provider-models">
                {p.models.slice(0, 2).map(m => (
                  <span key={m} className="model-tag">{m}</span>
                ))}
                {p.models.length > 2 && (
                  <span className="model-tag model-more">+{p.models.length - 2}</span>
                )}
              </div>
            </motion.div>
          ))}
        </div>
      </motion.div>

      {/* Recent Tasks */}
      <motion.div variants={item}>
        <div className="section-header">
          <h2 className="section-title">Recent Tasks</h2>
          {tasks.length > 0 && (
            <button className="btn btn-ghost" onClick={() => navigate('/history')}>
              View All
            </button>
          )}
        </div>
        {tasks.length === 0 ? (
          <div className="empty-state glass">
            <Globe size={40} className="empty-icon" />
            <h3>No tasks yet</h3>
            <p>Create your first task to start extracting data from the web</p>
            <button className="btn btn-primary" onClick={() => navigate('/new')}>
              <Zap size={16} /> Create Task
            </button>
          </div>
        ) : (
          <div className="tasks-table glass">
            <table>
              <thead>
                <tr>
                  <th>Task ID</th>
                  <th>Status</th>
                  <th>Started</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {tasks.slice(0, 5).map(t => (
                  <tr key={t.task_id} onClick={() => navigate(`/task/${t.task_id}`)}>
                    <td><code>{t.task_id}</code></td>
                    <td>
                      <span className={`status-badge status-${t.status}`}>
                        {t.status === 'success' && <CheckCircle size={12} />}
                        {t.status === 'running' && <Activity size={12} />}
                        {t.status === 'failed' && <XCircle size={12} />}
                        {t.status === 'queued' && <Clock size={12} />}
                        {t.status}
                      </span>
                    </td>
                    <td className="text-muted">{t.started_at || '—'}</td>
                    <td>
                      <button className="btn btn-sm btn-ghost">View</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </motion.div>
    </motion.div>
  )
}

export default Dashboard
