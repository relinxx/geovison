import { motion } from 'framer-motion'
import { Users, UserPlus, Edit, Trash2 } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'

const users = [
  {
    id: 1,
    name: 'John Smith',
    email: 'john.smith@geovision.com',
    role: 'Admin',
    status: 'Active',
    lastLogin: '2024-03-15',
  },
  {
    id: 2,
    name: 'Sarah Johnson',
    email: 'sarah.j@geovision.com',
    role: 'Urban Planner',
    status: 'Active',
    lastLogin: '2024-03-14',
  },
  {
    id: 3,
    name: 'Michael Chen',
    email: 'michael.c@geovision.com',
    role: 'GIS Analyst',
    status: 'Active',
    lastLogin: '2024-03-13',
  },
  {
    id: 4,
    name: 'Emily Davis',
    email: 'emily.d@geovision.com',
    role: 'Urban Planner',
    status: 'Active',
    lastLogin: '2024-03-12',
  },
  {
    id: 5,
    name: 'Robert Wilson',
    email: 'robert.w@geovision.com',
    role: 'GIS Analyst',
    status: 'Inactive',
    lastLogin: '2024-02-28',
  },
]

const roleStats = [
  { role: 'Admin', count: 1, color: 'from-red-500 to-orange-500' },
  { role: 'Urban Planner', count: 2, color: 'from-blue-500 to-cyan-500' },
  { role: 'GIS Analyst', count: 2, color: 'from-green-500 to-teal-500' },
]

export default function UsersPage() {
  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar />
      
      <main className="flex-1 overflow-auto">
        <div className="p-8">
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mb-8"
          >
            <div className="flex items-center justify-between">
              <div>
                <div className="flex items-center space-x-3 mb-4">
                  <div className="bg-gradient-to-r from-violet-500 to-purple-500 p-2 rounded-lg">
                    <Users className="w-6 h-6 text-white" />
                  </div>
                  <h1 className="text-4xl font-bold text-slate-900">User Management</h1>
                </div>
                <p className="text-slate-600">Manage user accounts and permissions</p>
              </div>
              <Button>
                <UserPlus className="w-5 h-5 mr-2" />
                Add New User
              </Button>
            </div>
          </motion.div>

          {/* Role Statistics */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
            {roleStats.map((stat, index) => (
              <motion.div
                key={stat.role}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
              >
                <Card>
                  <CardContent className="p-6">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm text-slate-600 mb-1">{stat.role}</p>
                        <p className="text-3xl font-bold text-slate-900">{stat.count}</p>
                      </div>
                      <div className={`bg-gradient-to-r ${stat.color} p-3 rounded-xl`}>
                        <Users className="w-6 h-6 text-white" />
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>

          {/* Users Table */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
          >
            <Card>
              <CardHeader>
                <CardTitle>All Users</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b border-slate-200">
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Name</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Email</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Role</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Status</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Last Login</th>
                        <th className="text-right py-3 px-4 font-semibold text-slate-700">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {users.map((user) => (
                        <tr key={user.id} className="border-b border-slate-100 hover:bg-slate-50">
                          <td className="py-4 px-4">
                            <div className="flex items-center space-x-3">
                              <div className="w-10 h-10 bg-gradient-to-r from-cyan-500 to-teal-500 rounded-full flex items-center justify-center text-white font-semibold">
                                {user.name.split(' ').map(n => n[0]).join('')}
                              </div>
                              <span className="font-medium text-slate-900">{user.name}</span>
                            </div>
                          </td>
                          <td className="py-4 px-4 text-slate-600">{user.email}</td>
                          <td className="py-4 px-4">
                            <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                              user.role === 'Admin' 
                                ? 'bg-red-100 text-red-700'
                                : user.role === 'Urban Planner'
                                ? 'bg-blue-100 text-blue-700'
                                : 'bg-green-100 text-green-700'
                            }`}>
                              {user.role}
                            </span>
                          </td>
                          <td className="py-4 px-4">
                            <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                              user.status === 'Active'
                                ? 'bg-green-100 text-green-700'
                                : 'bg-slate-100 text-slate-700'
                            }`}>
                              {user.status}
                            </span>
                          </td>
                          <td className="py-4 px-4 text-slate-600">{user.lastLogin}</td>
                          <td className="py-4 px-4">
                            <div className="flex justify-end space-x-2">
                              <Button variant="ghost" size="sm">
                                <Edit className="w-4 h-4" />
                              </Button>
                              <Button variant="ghost" size="sm">
                                <Trash2 className="w-4 h-4 text-red-500" />
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          {/* Admin Note */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
            className="mt-8"
          >
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
              <div className="flex items-start space-x-3">
                <div className="bg-amber-500 p-2 rounded-lg">
                  <Users className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900 mb-1">Admin Access Required</h3>
                  <p className="text-sm text-slate-600">
                    This page is restricted to administrators only. User management actions including 
                    add, edit, and delete are currently placeholder functions for demonstration purposes.
                  </p>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </main>
    </div>
  )
}
