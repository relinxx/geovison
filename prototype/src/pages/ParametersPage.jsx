import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Upload, ArrowRight } from 'lucide-react'
import Sidebar from '../components/Sidebar'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Input, Label, Select } from '../components/ui/Input'
import { Button } from '../components/ui/Button'

export default function ParametersPage() {
  const navigate = useNavigate()
  const [formData, setFormData] = useState({
    projectName: '',
    zoningLaw: '',
    landSuitability: '',
    environmentalConstraints: '',
    roadNetwork: '',
  })

  const handleSubmit = (e) => {
    e.preventDefault()
    navigate('/plans')
  }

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
            <h1 className="text-4xl font-bold text-slate-900 mb-2">Input Planning Parameters</h1>
            <p className="text-slate-600">Configure the parameters for AI-powered urban planning analysis</p>
          </motion.div>

          <div className="max-w-4xl">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.2 }}
            >
              <Card>
                <CardHeader>
                  <CardTitle>Project Configuration</CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleSubmit} className="space-y-6">
                    <div>
                      <Label htmlFor="projectName">Project Name</Label>
                      <Input
                        id="projectName"
                        placeholder="e.g., Downtown Redevelopment 2024"
                        value={formData.projectName}
                        onChange={(e) => setFormData({ ...formData, projectName: e.target.value })}
                        required
                      />
                    </div>

                    <div className="grid md:grid-cols-2 gap-6">
                      <div>
                        <Label htmlFor="zoningLaw">Zoning Laws</Label>
                        <Select
                          id="zoningLaw"
                          value={formData.zoningLaw}
                          onChange={(e) => setFormData({ ...formData, zoningLaw: e.target.value })}
                          required
                        >
                          <option value="">Select zoning type</option>
                          <option value="residential">Residential</option>
                          <option value="commercial">Commercial</option>
                          <option value="industrial">Industrial</option>
                          <option value="mixed">Mixed Use</option>
                        </Select>
                      </div>

                      <div>
                        <Label htmlFor="landSuitability">Land Suitability</Label>
                        <Select
                          id="landSuitability"
                          value={formData.landSuitability}
                          onChange={(e) => setFormData({ ...formData, landSuitability: e.target.value })}
                          required
                        >
                          <option value="">Select suitability</option>
                          <option value="high">High</option>
                          <option value="medium">Medium</option>
                          <option value="low">Low</option>
                        </Select>
                      </div>
                    </div>

                    <div>
                      <Label htmlFor="environmentalConstraints">Environmental Constraints</Label>
                      <Input
                        id="environmentalConstraints"
                        placeholder="e.g., Flood zones, Protected areas"
                        value={formData.environmentalConstraints}
                        onChange={(e) => setFormData({ ...formData, environmentalConstraints: e.target.value })}
                      />
                    </div>

                    <div>
                      <Label htmlFor="roadNetwork">Road Network Information</Label>
                      <Input
                        id="roadNetwork"
                        placeholder="e.g., Major highways, Transit routes"
                        value={formData.roadNetwork}
                        onChange={(e) => setFormData({ ...formData, roadNetwork: e.target.value })}
                      />
                    </div>

                    <div className="border-2 border-dashed border-slate-300 rounded-xl p-8 text-center hover:border-teal-500 transition-colors cursor-pointer">
                      <Upload className="w-12 h-12 text-slate-400 mx-auto mb-4" />
                      <p className="text-slate-700 font-medium mb-2">Upload Data Layers</p>
                      <p className="text-sm text-slate-500">
                        Drag and drop GIS files or click to browse
                      </p>
                      <p className="text-xs text-slate-400 mt-2">
                        Supported formats: SHP, GeoJSON, KML
                      </p>
                    </div>

                    <div className="flex justify-end space-x-4 pt-4">
                      <Button type="button" variant="outline">
                        Save as Draft
                      </Button>
                      <Button type="submit">
                        Proceed to AI Plan Generation
                        <ArrowRight className="w-4 h-4 ml-2" />
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>
            </motion.div>
          </div>
        </div>
      </main>
    </div>
  )
}
