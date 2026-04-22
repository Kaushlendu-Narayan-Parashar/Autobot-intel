import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ArrowLeft, CheckCircle, XCircle, Activity, Clock,
  Download, Copy, MousePointer, Type, Navigation, Eye,
  ScrollText, FileJson, Loader2
} from 'lucide-react'
import api from '../api'
import './TaskView.css'

const ACTION_ICONS = {
  click: MousePointer,
  type: Type,
  navigate: Navigation,
  scroll: ScrollText,
  extract: FileJson,
  done: CheckCircle,
  fail: XCircle,
  observe: Eye,
}

function TaskView() {
  const { taskId } = useParams()
  const navigate = useNavigate()
  const [task, setTask] = useState(null)
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(true)
  const [activeStep, setActiveStep] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        const [t, r] = await Promise.allSettled([
          api.getTask(taskId),
          api.getResults(taskId),
        ])
        if (t.status === 'fulfilled') setTask(t.value)
        if (r.status === 'fulfilled') setResults(r.value)
      } catch (e) {
        console.error(e)
      } finally {
        setLoading(false)
      }
    }
    load()
    // Poll if task is running
    const interval = setInterval(() => {
      if (task?.status === 'running' || task?.status === 'queued') load()
    }, 3000)
    return () => clearInterval(interval)
  }, [taskId, task?.status])

  if (loading) return <div className="page-loading"><div className="spinner" /><p>Loading task...</p></div>
  if (!task) return <div className="page-loading"><p>Task not found</p></div>

  const steps = results?.steps || []
  const isRunning = task.status === 'running'
  const statusClass = `status-${task.status}`

  return (
    <motion.div className="task-view" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      {/* Back & Header */}
      <button className="back-btn" onClick={() => navigate(-1)}>
        <ArrowLeft size={16} /> Back
      </button>

      <div className="tv-header glass">
        <div className="tv-header-info">
          <h1 className="tv-title">
            <code>{taskId}</code>
          </h1>
          <span className={`status-badge ${statusClass}`}>
            {task.status === 'running' && <Loader2 size={12} className="spinning" />}
            {task.status === 'success' && <CheckCircle size={12} />}
            {task.status === 'failed' && <XCircle size={12} />}
            {task.status === 'queued' && <Clock size={12} />}
            {task.status}
          </span>
        </div>
        {results?.output_file && (
          <button className="btn btn-ghost btn-sm">
            <Download size={14} /> Download Results
          </button>
        )}
      </div>

      <div className="tv-layout">
        {/* Steps Timeline */}
        <div className="tv-steps">
          <h3 className="tv-section-title">
            Agent Steps
            {isRunning && <span className="live-indicator">● LIVE</span>}
          </h3>
          <div className="steps-timeline">
            {steps.length === 0 && !isRunning && (
              <p className="text-muted" style={{ padding: '16px', fontSize: '0.85rem' }}>
                No step data available
              </p>
            )}
            {steps.map((step, i) => {
              const Icon = ACTION_ICONS[step.action] || Activity
              return (
                <motion.div
                  key={i}
                  className={`step-item ${activeStep === i ? 'expanded' : ''} ${step.success === false ? 'step-failed' : ''}`}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                  onClick={() => setActiveStep(activeStep === i ? null : i)}
                >
                  <div className="step-connector">
                    <div className={`step-dot ${step.success === false ? 'dot-error' : 'dot-success'}`}>
                      <Icon size={12} />
                    </div>
                    {i < steps.length - 1 && <div className="step-line" />}
                  </div>
                  <div className="step-content">
                    <div className="step-header">
                      <span className="step-number">Step {step.step || i + 1}</span>
                      <span className="step-action">{step.action}</span>
                    </div>
                    <p className="step-reason">{step.reason}</p>
                    <AnimatePresence>
                      {activeStep === i && step.selector && (
                        <motion.div
                          className="step-details"
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: 'auto', opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                        >
                          <code>selector: {step.selector}</code>
                          {step.text && <code>text: {step.text}</code>}
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                </motion.div>
              )
            })}
            {isRunning && (
              <motion.div
                className="step-item step-running"
                animate={{ opacity: [0.5, 1, 0.5] }}
                transition={{ repeat: Infinity, duration: 1.5 }}
              >
                <div className="step-connector">
                  <div className="step-dot dot-running"><Loader2 size={12} className="spinning" /></div>
                </div>
                <div className="step-content">
                  <span className="step-action">Agent is thinking...</span>
                </div>
              </motion.div>
            )}
          </div>
        </div>

        {/* Results Panel */}
        <div className="tv-results">
          <h3 className="tv-section-title">Extracted Data</h3>
          <div className="results-panel glass">
            {results?.data ? (
              <pre className="results-json">
                {JSON.stringify(results.data, null, 2)}
              </pre>
            ) : (
              <div className="results-empty">
                <FileJson size={32} className="empty-icon" />
                <p>{isRunning ? 'Waiting for results...' : 'No data extracted'}</p>
              </div>
            )}
          </div>
          {results?.total_steps && (
            <div className="tv-meta glass">
              <div className="meta-item">
                <span className="meta-label">Total Steps</span>
                <span className="meta-value">{results.total_steps}</span>
              </div>
              {results.output_file && (
                <div className="meta-item">
                  <span className="meta-label">Output File</span>
                  <code className="meta-value">{results.output_file}</code>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </motion.div>
  )
}

export default TaskView
