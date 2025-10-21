import { motion } from 'framer-motion'
import { BarChart3, CheckCircle, Clock, FolderOpen } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'

const stats = [
  {
    title: 'Total Projects',
    value: '12',
    icon: FolderOpen,
    color: 'from-blue-500 to-cyan-500',
  },
  {
    title: 'Approved Plans',
    value: '8',
    icon: CheckCircle,
    color: 'from-green-500 to-teal-500',
  },
  {
    title: 'Pending Approvals',
    value: '4',
    icon: Clock,
    color: 'from-orange-500 to-amber-500',
  },
  {
    title: 'AI Analyses',
    value: '24',
    icon: BarChart3,
    color: 'from-purple-500 to-pink-500',
  },
]

export default function Dashboard() {
  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar />
      
      <main className="flex-1 overflow-auto">
        <div className="p-8">
          {/* Header */}
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mb-8"
          >
            <h1 className="text-4xl font-bold text-slate-900 mb-2">Dashboard Overview</h1>
            <p className="text-slate-600">Welcome back! Here's what's happening with your projects.</p>
          </motion.div>

          {/* Stats Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
            {stats.map((stat, index) => {
              const Icon = stat.icon
              return (
                <motion.div
                  key={stat.title}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.5, delay: index * 0.1 }}
                >
                  <Card className="hover:shadow-xl transition-shadow duration-300">
                    <CardContent className="p-6">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-sm text-slate-600 mb-1">{stat.title}</p>
                          <p className="text-3xl font-bold text-slate-900">{stat.value}</p>
                        </div>
                        <div className={`bg-gradient-to-r ${stat.color} p-3 rounded-xl`}>
                          <Icon className="w-6 h-6 text-white" />
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
              )
            })}
          </div>

          {/* Recent Activity */}
          <div className="grid lg:grid-cols-2 gap-6">
            <motion.div
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.5, delay: 0.4 }}
            >
              <Card>
                <CardHeader>
                  <CardTitle>Recent Projects</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {[
                      { name: 'Downtown Redevelopment', status: 'In Progress', date: '2 days ago' },
                      { name: 'Green Belt Expansion', status: 'Approved', date: '1 week ago' },
                      { name: 'Transit Hub Planning', status: 'Under Review', date: '2 weeks ago' },
                    ].map((project, i) => (
                      <div key={i} className="flex items-center justify-between p-4 bg-slate-50 rounded-lg">
                        <div>
                          <p className="font-medium text-slate-900">{project.name}</p>
                          <p className="text-sm text-slate-600">{project.date}</p>
                        </div>
                        <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                          project.status === 'Approved' 
                            ? 'bg-green-100 text-green-700'
                            : project.status === 'In Progress'
                            ? 'bg-blue-100 text-blue-700'
                            : 'bg-orange-100 text-orange-700'
                        }`}>
                          {project.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.5, delay: 0.5 }}
            >
              <Card>
                <CardHeader>
                  <CardTitle>Quick Actions</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    {[
                      { label: 'Start New Project', icon: FolderOpen },
                      { label: 'Generate AI Plan', icon: BarChart3 },
                      { label: 'Review Pending Plans', icon: Clock },
                      { label: 'Export Reports', icon: CheckCircle },
                    ].map((action, i) => {
                      const Icon = action.icon
                      return (
                        <button
                          key={i}
                          className="w-full flex items-center space-x-3 p-4 bg-gradient-to-r from-slate-50 to-slate-100 hover:from-cyan-50 hover:to-teal-50 rounded-lg transition-all duration-200 text-left"
                        >
                          <Icon className="w-5 h-5 text-teal-600" />
                          <span className="font-medium text-slate-900">{action.label}</span>
                        </button>
                      )
                    })}
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          </div>
        </div>
      </main>
    </div>
  )
}
