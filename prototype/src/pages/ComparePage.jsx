import { motion } from 'framer-motion'
import { GitCompare, CheckCircle } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import MapPlaceholder from '../components/MapPlaceholder'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'

const plans = [
  {
    id: 1,
    name: 'Sustainable Growth',
    score: 92,
    metrics: {
      greenSpace: '30%',
      density: 'Medium',
      transit: 'High',
      economic: 'Medium',
    },
  },
  {
    id: 2,
    name: 'Economic Development',
    score: 88,
    metrics: {
      greenSpace: '15%',
      density: 'High',
      transit: 'Medium',
      economic: 'High',
    },
  },
  {
    id: 3,
    name: 'Community-Focused',
    score: 85,
    metrics: {
      greenSpace: '25%',
      density: 'Low',
      transit: 'Medium',
      economic: 'Low',
    },
  },
]

export default function ComparePage() {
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
              <div className="bg-gradient-to-r from-blue-500 to-cyan-500 p-2 rounded-lg">
                <GitCompare className="w-6 h-6 text-white" />
              </div>
              <h1 className="text-4xl font-bold text-slate-900">Compare Plans</h1>
            </div>
            <p className="text-slate-600">Side-by-side comparison of AI-generated urban planning options</p>
          </motion.div>

          {/* Map Comparison */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            className="grid lg:grid-cols-3 gap-6 mb-8"
          >
            {plans.map((plan, index) => (
              <Card key={plan.id}>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle>{plan.name}</CardTitle>
                    <div className="bg-gradient-to-r from-green-500 to-teal-500 text-white px-3 py-1 rounded-full text-sm font-bold">
                      {plan.score}%
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <MapPlaceholder className="h-64" title={`Plan ${plan.id}`} />
                </CardContent>
              </Card>
            ))}
          </motion.div>

          {/* Metrics Comparison */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
          >
            <Card>
              <CardHeader>
                <CardTitle>Metrics Comparison</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b border-slate-200">
                        <th className="text-left py-3 px-4 font-semibold text-slate-700">Metric</th>
                        {plans.map((plan) => (
                          <th key={plan.id} className="text-center py-3 px-4 font-semibold text-slate-700">
                            {plan.name}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      <tr className="border-b border-slate-100 hover:bg-slate-50">
                        <td className="py-3 px-4 font-medium text-slate-700">Green Space</td>
                        {plans.map((plan) => (
                          <td key={plan.id} className="text-center py-3 px-4 text-slate-600">
                            {plan.metrics.greenSpace}
                          </td>
                        ))}
                      </tr>
                      <tr className="border-b border-slate-100 hover:bg-slate-50">
                        <td className="py-3 px-4 font-medium text-slate-700">Population Density</td>
                        {plans.map((plan) => (
                          <td key={plan.id} className="text-center py-3 px-4 text-slate-600">
                            {plan.metrics.density}
                          </td>
                        ))}
                      </tr>
                      <tr className="border-b border-slate-100 hover:bg-slate-50">
                        <td className="py-3 px-4 font-medium text-slate-700">Transit Access</td>
                        {plans.map((plan) => (
                          <td key={plan.id} className="text-center py-3 px-4 text-slate-600">
                            {plan.metrics.transit}
                          </td>
                        ))}
                      </tr>
                      <tr className="hover:bg-slate-50">
                        <td className="py-3 px-4 font-medium text-slate-700">Economic Impact</td>
                        {plans.map((plan) => (
                          <td key={plan.id} className="text-center py-3 px-4 text-slate-600">
                            {plan.metrics.economic}
                          </td>
                        ))}
                      </tr>
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          {/* Action Buttons */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
            className="flex justify-center space-x-4 mt-8"
          >
            <Button variant="outline" size="lg">
              Generate New Options
            </Button>
            <Button size="lg">
              <CheckCircle className="w-5 h-5 mr-2" />
              Select Preferred Plan
            </Button>
          </motion.div>
        </div>
      </main>
    </div>
  )
}
