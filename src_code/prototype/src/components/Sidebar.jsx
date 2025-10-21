import { Link, useLocation } from 'react-router-dom'
import { 
  LayoutDashboard, 
  Settings, 
  Sparkles, 
  GitCompare, 
  FileText, 
  Users,
  Map,
  ChevronLeft,
  ChevronRight
} from 'lucide-react'
import { useState } from 'react'
import { cn } from '@/lib/utils'

const menuItems = [
  { path: '/dashboard', label: 'Dashboard Overview', icon: LayoutDashboard },
  { path: '/parameters', label: 'Input Parameters', icon: Settings },
  { path: '/plans', label: 'Generate Plans', icon: Sparkles },
  { path: '/compare', label: 'Compare Plans', icon: GitCompare },
  { path: '/reports', label: 'Reports', icon: FileText },
  { path: '/users', label: 'User Management', icon: Users, adminOnly: true },
]

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(false)
  const location = useLocation()

  return (
    <aside 
      className={cn(
        'bg-gradient-to-b from-slate-900 to-slate-800 text-white h-screen sticky top-0 transition-all duration-300',
        collapsed ? 'w-20' : 'w-64'
      )}
    >
      <div className="flex items-center justify-between p-4 border-b border-slate-700">
        {!collapsed && (
          <div className="flex items-center space-x-2">
            <Map className="w-6 h-6 text-teal-400" />
            <span className="font-bold text-lg">GeoVision</span>
          </div>
        )}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="p-2 rounded-lg hover:bg-slate-700 transition-colors"
        >
          {collapsed ? <ChevronRight className="w-5 h-5" /> : <ChevronLeft className="w-5 h-5" />}
        </button>
      </div>

      <nav className="p-4 space-y-2">
        {menuItems.map((item) => {
          const Icon = item.icon
          const isActive = location.pathname === item.path
          
          return (
            <Link
              key={item.path}
              to={item.path}
              className={cn(
                'flex items-center space-x-3 px-4 py-3 rounded-lg transition-all duration-200',
                isActive 
                  ? 'bg-gradient-to-r from-cyan-500 to-teal-500 text-white shadow-lg' 
                  : 'hover:bg-slate-700 text-slate-300 hover:text-white'
              )}
              title={collapsed ? item.label : ''}
            >
              <Icon className="w-5 h-5 flex-shrink-0" />
              {!collapsed && <span className="font-medium">{item.label}</span>}
            </Link>
          )
        })}
      </nav>
    </aside>
  )
}
