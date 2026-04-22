import { NavLink, useLocation } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  LayoutDashboard, PlusCircle, Server, History, Zap, Bot
} from 'lucide-react'
import './Sidebar.css'

const NAV_ITEMS = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/new', label: 'New Task', icon: PlusCircle },
  { path: '/providers', label: 'AI Providers', icon: Server },
  { path: '/history', label: 'History', icon: History },
]

function Sidebar() {
  const location = useLocation()

  return (
    <motion.aside
      className="sidebar glass"
      initial={{ x: -260 }}
      animate={{ x: 0 }}
      transition={{ type: 'spring', damping: 25, stiffness: 200 }}
    >
      {/* Logo */}
      <div className="sidebar-logo">
        <div className="logo-icon">
          <Bot size={24} />
          <Zap size={12} className="logo-zap" />
        </div>
        <div className="logo-text">
          <span className="logo-title">Autobot Intel</span>
          <span className="logo-subtitle">AI Web Agent</span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="sidebar-nav">
        {NAV_ITEMS.map(({ path, label, icon: Icon }) => {
          const isActive = location.pathname === path
          return (
            <NavLink key={path} to={path} className="nav-link-wrapper">
              <motion.div
                className={`nav-item ${isActive ? 'active' : ''}`}
                whileHover={{ x: 4 }}
                whileTap={{ scale: 0.98 }}
              >
                {isActive && (
                  <motion.div
                    className="nav-active-bg"
                    layoutId="activeNav"
                    transition={{ type: 'spring', damping: 25, stiffness: 300 }}
                  />
                )}
                <Icon size={18} className="nav-icon" />
                <span className="nav-label">{label}</span>
              </motion.div>
            </NavLink>
          )
        })}
      </nav>

      {/* Status */}
      <div className="sidebar-footer">
        <div className="status-indicator">
          <div className="status-dot status-online" />
          <span>System Online</span>
        </div>
        <span className="version-badge">v1.0.0</span>
      </div>
    </motion.aside>
  )
}

export default Sidebar
