import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Map, Sparkles, Users, TrendingUp, ArrowRight } from 'lucide-react'
import Navbar from '../components/Navbar'
import { Button } from '../components/ui/Button'

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-cyan-50 to-teal-50">
      <Navbar />
      
      {/* Hero Section */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-grid-pattern opacity-5"></div>
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20 relative">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
            className="text-center"
          >
            <div className="inline-flex items-center space-x-2 bg-teal-100 text-teal-700 px-4 py-2 rounded-full mb-6">
              <Sparkles className="w-4 h-4" />
              <span className="text-sm font-medium">AI-Powered Urban Planning</span>
            </div>
            
            <h1 className="text-6xl md:text-7xl font-bold mb-6">
              <span className="bg-gradient-to-r from-cyan-600 to-teal-600 bg-clip-text text-transparent">
                GeoVision
              </span>
            </h1>
            
            <p className="text-2xl text-slate-600 mb-4 max-w-3xl mx-auto">
              AI-powered GIS-based Urban Planning Tool
            </p>
            
            <p className="text-lg text-slate-500 mb-12 max-w-2xl mx-auto">
              Transform urban planning with intelligent geospatial analysis, 
              automated land-use optimization, and data-driven decision making.
            </p>
            
            <div className="flex items-center justify-center space-x-4">
              <Link to="/login">
                <Button size="lg" variant="outline">
                  Login
                </Button>
              </Link>
              <Link to="/dashboard">
                <Button size="lg">
                  Get Started
                  <ArrowRight className="w-5 h-5 ml-2" />
                </Button>
              </Link>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Features Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <div className="grid md:grid-cols-3 gap-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            className="glass p-8 rounded-2xl"
          >
            <div className="bg-gradient-to-r from-cyan-500 to-teal-500 w-12 h-12 rounded-lg flex items-center justify-center mb-4">
              <Map className="w-6 h-6 text-white" />
            </div>
            <h3 className="text-xl font-semibold mb-3">GIS Integration</h3>
            <p className="text-slate-600">
              Seamlessly integrate geospatial data layers for comprehensive urban analysis.
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
            className="glass p-8 rounded-2xl"
          >
            <div className="bg-gradient-to-r from-cyan-500 to-teal-500 w-12 h-12 rounded-lg flex items-center justify-center mb-4">
              <Sparkles className="w-6 h-6 text-white" />
            </div>
            <h3 className="text-xl font-semibold mb-3">AI-Powered Plans</h3>
            <p className="text-slate-600">
              Generate optimized urban planning solutions using advanced AI algorithms.
            </p>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
            className="glass p-8 rounded-2xl"
          >
            <div className="bg-gradient-to-r from-cyan-500 to-teal-500 w-12 h-12 rounded-lg flex items-center justify-center mb-4">
              <TrendingUp className="w-6 h-6 text-white" />
            </div>
            <h3 className="text-xl font-semibold mb-3">Data-Driven Insights</h3>
            <p className="text-slate-600">
              Make informed decisions with comprehensive reports and analytics.
            </p>
          </motion.div>
        </div>
      </section>
    </div>
  )
}
