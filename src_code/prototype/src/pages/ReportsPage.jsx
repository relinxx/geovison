import { motion } from 'framer-motion'
import { FileText, Download, Image } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'

const reports = [
  {
    id: 1,
    name: 'Downtown Redevelopment Analysis',
    date: '2024-03-15',
    status: 'Completed',
    type: 'Full Analysis',
  },
  {
    id: 2,
    name: 'Green Belt Expansion Study',
    date: '2024-03-10',
    status: 'Completed',
    type: 'Environmental Impact',
  },
  {
    id: 3,
    name: 'Transit Hub Planning Report',
    date: '2024-03-05',
    status: 'Completed',
    type: 'Infrastructure',
  },
  {
    id: 4,
    name: 'Residential Zone Assessment',
    date: '2024-02-28',
    status: 'Completed',
    type: 'Zoning Analysis',
  },
]

const summaryStats = [
  { label: 'Total Reports', value: '24' },
  { label: 'This Month', value: '4' },
  { label: 'Pending Review', value: '2' },
  { label: 'Exported', value: '18' },
]

export default function ReportsPage() {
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
            <div className="flex items-center space-x-3 mb-4">
              <div className="bg-gradient-to-r from-indigo-500 to-purple-500 p-2 rounded-lg">
                <FileText className="w-6 h-6 text-white" />
              </div>
              <h1 className="text-4xl font-bold text-slate-900">Reports</h1>
            </div>
            <p className="text-slate-600">View and export project reports and analytics</p>
          </motion.div>

          {/* Summary Stats */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
            {summaryStats.map((stat, index) => (
              <motion.div
                key={stat.label}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
              >
                <Card>
                  <CardContent className="p-6 text-center">
                    <p className="text-3xl font-bold text-slate-900 mb-1">{stat.value}</p>
                    <p className="text-sm text-slate-600">{stat.label}</p>
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>

          {/* Reports Table */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
          >
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Recent Reports</CardTitle>
                  <div className="flex space-x-2">
                    <Button variant="outline" size="sm">
                      <Download className="w-4 h-4 mr-2" />
                      Export as PDF
                    </Button>
                    <Button variant="outline" size="sm">
                      <Image className="w-4 h-4 mr-2" />
                      Export as PNG
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b border-slate-200">
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Report Name</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Type</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Date</th>
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Status</th>
                        <th className="text-right py-3 px-4 font-semibold text-slate-700">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {reports.map((report) => (
                        <tr key={report.id} className="border-b border-slate-100 hover:bg-slate-50">
                          <td className="py-4 px-4">
                            <div className="flex items-center space-x-3">
                              <FileText className="w-5 h-5 text-teal-600" />
                              <span className="font-medium text-slate-900">{report.name}</span>
                            </div>
                          </td>
                          <td className="py-4 px-4 text-slate-600">{report.type}</td>
                          <td className="py-4 px-4 text-slate-600">{report.date}</td>
                          <td className="py-4 px-4">
                            <span className="px-3 py-1 bg-green-100 text-green-700 rounded-full text-xs font-medium">
                              {report.status}
                            </span>
                          </td>
                          <td className="py-4 px-4">
                            <div className="flex justify-end space-x-2">
                              <Button variant="ghost" size="sm">
                                View
                              </Button>
                              <Button variant="ghost" size="sm">
                                <Download className="w-4 h-4" />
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

          {/* Export Options */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
            className="mt-8"
          >
            <Card>
              <CardHeader>
                <CardTitle>Export Options</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid md:grid-cols-2 gap-4">
                  <div className="p-6 bg-gradient-to-br from-blue-50 to-cyan-50 rounded-xl border border-blue-200">
                    <FileText className="w-8 h-8 text-blue-600 mb-3" />
                    <h3 className="font-semibold text-slate-900 mb-2">PDF Report</h3>
                    <p className="text-sm text-slate-600 mb-4">
                      Generate comprehensive PDF reports with all project data and visualizations
                    </p>
                    <Button variant="outline" className="w-full">
                      Generate PDF
                    </Button>
                  </div>
                  <div className="p-6 bg-gradient-to-br from-purple-50 to-pink-50 rounded-xl border border-purple-200">
                    <Image className="w-8 h-8 text-purple-600 mb-3" />
                    <h3 className="font-semibold text-slate-900 mb-2">PNG Export</h3>
                    <p className="text-sm text-slate-600 mb-4">
                      Export high-resolution map visualizations and charts as PNG images
                    </p>
                    <Button variant="outline" className="w-full">
                      Export PNG
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        </div>
      </main>
    </div>
  )
}
