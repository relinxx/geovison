import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Sparkles, GitCompare, CheckCircle } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import MapPlaceholder from '../components/MapPlaceholder'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'

const planOptions = [
  {
    id: 1,
    name: 'Sustainable Growth Plan',
    description: 'Focuses on green spaces and sustainable development with mixed-use zoning.',
    score: 92,
    features: ['30% Green Space', 'Mixed-Use Zoning', 'Public Transit Integration'],
  },
  {
    id: 2,
    name: 'Economic Development Plan',
    description: 'Prioritizes commercial zones and economic growth opportunities.',
    score: 88,
    features: ['Commercial Corridors', 'Industrial Zones', 'Business Parks'],
  },
  {
    id: 3,
    name: 'Community-Focused Plan',
    description: 'Emphasizes residential areas, schools, and community facilities.',
    score: 85,
    features: ['Residential Priority', 'Community Centers', 'Educational Facilities'],
  },
]

export default function PlansPage() {
  const navigate = useNavigate()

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
              <div className="bg-gradient-to-r from-purple-500 to-pink-500 p-2 rounded-lg">
                <Sparkles className="w-6 h-6 text-white" />
              </div>
              <h1 className="text-4xl font-bold text-slate-900">AI-Generated Plans</h1>
            </div>
            <p className="text-slate-600">Review and select from AI-optimized urban planning options</p>
          </motion.div>

          <div className="grid lg:grid-cols-3 gap-6 mb-8">
            {planOptions.map((plan, index) => (
              <motion.div
                key={plan.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
              >
                <Card className="h-full hover:shadow-xl transition-shadow duration-300">
                  <CardHeader>
                    <div className="flex items-center justify-between mb-2">
                      <CardTitle className="text-lg">{plan.name}</CardTitle>
                      <div className="bg-gradient-to-r from-green-500 to-teal-500 text-white px-3 py-1 rounded-full text-sm font-bold">
                        {plan.score}%
                      </div>
                    </div>
                    <p className="text-sm text-slate-600">{plan.description}</p>
                  </CardHeader>
                  <CardContent>
                    <MapPlaceholder className="h-48 mb-4" title={`Plan ${plan.id} Preview`} />
                    
                    <div className="space-y-2 mb-4">
                      <p className="text-sm font-medium text-slate-700">Key Features:</p>
                      {plan.features.map((feature, i) => (
                        <div key={i} className="flex items-center space-x-2 text-sm text-slate-600">
                          <CheckCircle className="w-4 h-4 text-teal-500" />
                          <span>{feature}</span>
                        </div>
                      ))}
                    </div>

                    <div className="space-y-2">
                      <Button className="w-full" variant="outline">
                        View Details
                      </Button>
                      <Button className="w-full">
                        Select Plan
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            ))}
          </div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
            className="flex justify-center"
          >
            <Button size="lg" onClick={() => navigate('/compare')}>
              <GitCompare className="w-5 h-5 mr-2" />
              Compare All Plans
            </Button>
          </motion.div>
        </div>
      </main>
    </div>
  )
}
