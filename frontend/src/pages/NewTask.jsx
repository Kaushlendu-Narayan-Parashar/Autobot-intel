import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Zap, Globe, FileText, ChevronDown, Loader2, CheckCircle, AlertCircle } from 'lucide-react'
import api from '../api'
import './NewTask.css'

function NewTask() {
  const [task, setTask] = useState('')
  const [url, setUrl] = useState('')
  const [format, setFormat] = useState('json')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  async function handleSubmit(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const res = await api.submitTask(task, url, format)
      setResult(res)
      setTimeout(() => navigate(`/task/${res.task_id}`), 1500)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const examples = [
    { task: 'Extract all product names and prices', url: 'https://example.com/products' },
    { task: 'Get article titles and publication dates', url: 'https://news.example.com' },
    { task: 'Scrape job listings with company and salary', url: 'https://jobs.example.com' },
  ]

  return (
    <motion.div
      className="new-task-page"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
    >
      <div className="page-header">
        <h1 className="page-title">New Task</h1>
        <p className="page-subtitle">Tell the AI agent what to extract from a website</p>
      </div>

      <div className="new-task-layout">
        <form className="task-form glass" onSubmit={handleSubmit}>
          {/* Task Description */}
          <div className="form-group">
            <label className="form-label">
              <FileText size={14} />
              What should the agent do?
            </label>
            <textarea
              className="form-textarea"
              value={task}
              onChange={(e) => setTask(e.target.value)}
              placeholder="e.g., Extract all product names, prices, and ratings from the search results page"
              rows={4}
              required
              minLength={3}
            />
            <span className="form-hint">{task.length}/2000 characters</span>
          </div>

          {/* URL */}
          <div className="form-group">
            <label className="form-label">
              <Globe size={14} />
              Starting URL
            </label>
            <input
              type="url"
              className="form-input"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://example.com/products"
              required
            />
          </div>

          {/* Output Format */}
          <div className="form-group">
            <label className="form-label">Output Format</label>
            <div className="format-options">
              {['json', 'csv', 'html'].map((f) => (
                <motion.button
                  key={f}
                  type="button"
                  className={`format-btn ${format === f ? 'active' : ''}`}
                  onClick={() => setFormat(f)}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                >
                  {f.toUpperCase()}
                </motion.button>
              ))}
            </div>
          </div>

          {/* Submit */}
          <motion.button
            type="submit"
            className="btn btn-primary btn-lg"
            disabled={loading || !task || !url}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
          >
            {loading ? (
              <>
                <Loader2 size={18} className="spinning" />
                Launching Agent...
              </>
            ) : (
              <>
                <Zap size={18} />
                Launch Agent
              </>
            )}
          </motion.button>

          {/* Success / Error Messages */}
          <AnimatePresence>
            {result && (
              <motion.div
                className="alert alert-success"
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
              >
                <CheckCircle size={18} />
                <div>
                  <strong>Task submitted!</strong>
                  <p>ID: <code>{result.task_id}</code> — Redirecting...</p>
                </div>
              </motion.div>
            )}
            {error && (
              <motion.div
                className="alert alert-error"
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
              >
                <AlertCircle size={18} />
                <div>
                  <strong>Error</strong>
                  <p>{error}</p>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </form>

        {/* Examples Panel */}
        <div className="examples-panel">
          <h3 className="examples-title">Quick Examples</h3>
          <div className="examples-list">
            {examples.map((ex, i) => (
              <motion.button
                key={i}
                className="example-card glass"
                onClick={() => { setTask(ex.task); setUrl(ex.url); }}
                whileHover={{ x: 4 }}
              >
                <span className="example-task">{ex.task}</span>
                <span className="example-url">{ex.url}</span>
              </motion.button>
            ))}
          </div>
        </div>
      </div>
    </motion.div>
  )
}

export default NewTask
