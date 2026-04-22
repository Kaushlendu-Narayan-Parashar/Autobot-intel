import { Routes, Route } from 'react-router-dom'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import NewTask from './pages/NewTask'
import TaskView from './pages/TaskView'
import Providers from './pages/Providers'
import History from './pages/History'
import './App.css'

function App() {
  return (
    <div className="app bg-mesh">
      <Sidebar />
      <main className="main-content">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/new" element={<NewTask />} />
          <Route path="/task/:taskId" element={<TaskView />} />
          <Route path="/providers" element={<Providers />} />
          <Route path="/history" element={<History />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
