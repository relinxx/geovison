import { X, TrendingUp, AlertTriangle, CheckCircle, BarChart3 } from 'lucide-react';
import { motion } from 'motion/react';
import { LandUseZone, Metrics } from '../types';
import { BarChart, Bar, PieChart, Pie, Cell, ResponsiveContainer, RadarChart, PolarGrid, PolarAngleAxis, Radar } from 'recharts';
import { COLORS } from '../config/constants';

interface AgentDetailPanelProps {
  agent: string;
  onClose: () => void;
  metrics: Metrics;
  zones: LandUseZone[];
  enabledLayers: string[];
}

export function AgentDetailPanel({ agent, onClose, metrics, zones, enabledLayers }: AgentDetailPanelProps) {
  const getAgentData = () => {
    switch (agent) {
      case 'environmental':
        return {
          title: 'Environmental Agent',
          color: COLORS.primary,
          description: 'Analyzes environmental constraints and generates risk heatmaps for optimal land-use planning.',
          metrics: [
            { label: 'Risk Index', value: metrics.environmental.toFixed(1), status: 'low' },
            { label: 'Green Coverage', value: `${metrics.greenArea}%`, status: 'good' },
            { label: 'Flood Zones', value: enabledLayers.includes('flood') ? 'Active' : 'Inactive', status: enabledLayers.includes('flood') ? 'warning' : 'neutral' },
          ],
          charts: {
            risk: [
              { zone: 'Zone 1', risk: 2.1 },
              { zone: 'Zone 2', risk: 3.8 },
              { zone: 'Zone 3', risk: 1.9 },
              { zone: 'Zone 4', risk: 4.2 },
              { zone: 'Zone 5', risk: 2.7 },
            ],
            environmental: [
              { category: 'Air Quality', value: 85 },
              { category: 'Water', value: 78 },
              { category: 'Soil', value: 92 },
              { category: 'Biodiversity', value: 88 },
              { category: 'Climate', value: 75 },
            ]
          }
        };
      case 'zoning':
        return {
          title: 'Zoning Agent',
          color: COLORS.secondary,
          description: 'Manages zoning regulations and ensures compliance with allowed vs restricted land-type grids.',
          metrics: [
            { label: 'Compliance', value: `${metrics.zoning}%`, status: 'good' },
            { label: 'Violations', value: '3', status: 'warning' },
            { label: 'Zoning Laws', value: enabledLayers.includes('zoning') ? 'Active' : 'Inactive', status: enabledLayers.includes('zoning') ? 'good' : 'neutral' },
          ],
          charts: {
            compliance: zones.map(z => ({ zone: z.id, compliance: z.compliance })),
            distribution: [
              { type: 'Residential', value: zones.filter(z => z.type === 'residential').length },
              { type: 'Commercial', value: zones.filter(z => z.type === 'commercial').length },
              { type: 'Industrial', value: zones.filter(z => z.type === 'industrial').length },
              { type: 'Mixed', value: zones.filter(z => z.type === 'mixed').length },
              { type: 'Green', value: zones.filter(z => z.type === 'green').length },
            ]
          }
        };
      case 'population':
        return {
          title: 'Population Agent',
          color: COLORS.accent,
          description: 'Generates AI-powered population distribution scenarios and density optimization strategies.',
          metrics: [
            { label: 'Population', value: metrics.population.toLocaleString(), status: 'good' },
            { label: 'Density', value: '5.8k/km²', status: 'neutral' },
            { label: 'Growth Rate', value: '+2.4%', status: 'good' },
          ],
          charts: {
            distribution: zones.filter(z => z.population).map(z => ({ 
              zone: `Zone ${z.id}`, 
              population: z.population 
            })),
            scenarios: [
              { scenario: 'Current', score: 75 },
              { scenario: 'Optimized', score: 92 },
              { scenario: 'Conservative', score: 68 },
              { scenario: 'Growth', score: 85 },
            ]
          }
        };
      default:
        return null;
    }
  };

  const data = getAgentData();
  if (!data) return null;

  const chartColors = [COLORS.primary, COLORS.secondary, COLORS.accent, COLORS.warning, COLORS.danger];

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-6"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.9, opacity: 0 }}
        onClick={(e) => e.stopPropagation()}
        className="bg-[#0F1F3D] rounded-2xl border-2 border-[#1a2f4d] max-w-4xl w-full max-h-[90vh] overflow-hidden shadow-[0_0_60px_rgba(0,0,0,0.5)]"
      >
        {/* Header */}
        <div 
          className="p-6 border-b border-[#1a2f4d] relative overflow-hidden"
          style={{ 
            background: `linear-gradient(135deg, ${data.color}15 0%, transparent 100%)`
          }}
        >
          <div className="flex items-start justify-between relative z-10">
            <div>
              <h2 className="text-2xl text-[#D8E2F0] mb-2">{data.title}</h2>
              <p className="text-sm text-[#D8E2F0]/70 max-w-2xl">{data.description}</p>
            </div>
            <button
              onClick={onClose}
              className="w-10 h-10 rounded-xl bg-[#1a2f4d] hover:bg-[#FF6B9D]/20 border border-[#1a2f4d] hover:border-[#FF6B9D] transition-all duration-300 flex items-center justify-center"
            >
              <X className="w-5 h-5 text-[#D8E2F0]" />
            </button>
          </div>
          
          {/* Decorative glow */}
          <div 
            className="absolute top-0 right-0 w-64 h-64 rounded-full blur-3xl opacity-20"
            style={{ backgroundColor: data.color }}
          />
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(90vh-140px)] custom-scrollbar">
          {/* Key Metrics */}
          <div className="mb-6">
            <h3 className="text-sm text-[#D8E2F0]/70 mb-3 flex items-center gap-2">
              <BarChart3 className="w-4 h-4" />
              Key Metrics
            </h3>
            <div className="grid grid-cols-3 gap-4">
              {data.metrics.map((metric, idx) => (
                <div
                  key={idx}
                  className="bg-[#0A1630] rounded-xl p-4 border border-[#1a2f4d] hover:border-[#4FFFA7]/30 transition-all duration-300"
                >
                  <div className="flex items-start justify-between mb-2">
                    <span className="text-xs text-[#D8E2F0]/60">{metric.label}</span>
                    {metric.status === 'good' && <CheckCircle className="w-4 h-4 text-[#4FFFA7]" />}
                    {metric.status === 'warning' && <AlertTriangle className="w-4 h-4 text-[#FFB86C]" />}
                    {metric.status === 'low' && <TrendingUp className="w-4 h-4 text-[#3BC7F5]" />}
                  </div>
                  <div className="text-xl" style={{ color: data.color }}>{metric.value}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Charts Section */}
          <div className="grid grid-cols-2 gap-6">
            {/* Chart 1 */}
            <div className="bg-[#0A1630] rounded-xl p-4 border border-[#1a2f4d]">
              <h4 className="text-sm text-[#D8E2F0] mb-4">
                {agent === 'environmental' && 'Risk Analysis by Zone'}
                {agent === 'zoning' && 'Compliance by Zone'}
                {agent === 'population' && 'Population Distribution'}
              </h4>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={
                  agent === 'environmental' ? data.charts.risk :
                  agent === 'zoning' ? data.charts.compliance :
                  data.charts.distribution
                }>
                  <Bar 
                    dataKey={agent === 'environmental' ? 'risk' : agent === 'zoning' ? 'compliance' : 'population'}
                    fill={data.color} 
                    radius={[8, 8, 0, 0]} 
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Chart 2 */}
            <div className="bg-[#0A1630] rounded-xl p-4 border border-[#1a2f4d]">
              <h4 className="text-sm text-[#D8E2F0] mb-4">
                {agent === 'environmental' && 'Environmental Factors'}
                {agent === 'zoning' && 'Zone Type Distribution'}
                {agent === 'population' && 'Scenario Comparison'}
              </h4>
              {agent === 'environmental' && (
                <ResponsiveContainer width="100%" height={200}>
                  <RadarChart data={data.charts.environmental}>
                    <PolarGrid stroke="#1a2f4d" />
                    <PolarAngleAxis dataKey="category" tick={{ fill: '#D8E2F0', fontSize: 10 }} />
                    <Radar dataKey="value" stroke={data.color} fill={data.color} fillOpacity={0.3} />
                  </RadarChart>
                </ResponsiveContainer>
              )}
              {agent === 'zoning' && (
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart>
                    <Pie
                      data={data.charts.distribution}
                      dataKey="value"
                      nameKey="type"
                      cx="50%"
                      cy="50%"
                      outerRadius={70}
                      label={(entry) => entry.type}
                    >
                      {data.charts.distribution.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={chartColors[index % chartColors.length]} />
                      ))}
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
              )}
              {agent === 'population' && (
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={data.charts.scenarios} layout="vertical">
                    <Bar dataKey="score" fill={data.color} radius={[0, 8, 8, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          {/* Recommendations */}
          <div className="mt-6 bg-[#0A1630] rounded-xl p-4 border border-[#1a2f4d]">
            <h4 className="text-sm text-[#D8E2F0] mb-3">AI Recommendations</h4>
            <div className="space-y-2">
              <div className="flex items-start gap-3">
                <div className="w-1.5 h-1.5 rounded-full mt-1.5" style={{ backgroundColor: data.color }} />
                <p className="text-sm text-[#D8E2F0]/70">
                  {agent === 'environmental' && 'Consider increasing green buffer zones near high-risk flood areas'}
                  {agent === 'zoning' && 'Zone 5 shows low compliance - recommend rezoning to mixed-use'}
                  {agent === 'population' && 'Optimized scenario shows 23% improvement in density distribution'}
                </p>
              </div>
              <div className="flex items-start gap-3">
                <div className="w-1.5 h-1.5 rounded-full mt-1.5" style={{ backgroundColor: data.color }} />
                <p className="text-sm text-[#D8E2F0]/70">
                  {agent === 'environmental' && 'Air quality metrics suggest relocating industrial zones'}
                  {agent === 'zoning' && 'Current residential distribution meets target allocation'}
                  {agent === 'population' && 'Growth scenario predicts +2,400 residents by 2026'}
                </p>
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="mt-6 flex gap-3">
            <button 
              className="flex-1 py-3 px-4 bg-[#1a2f4d] hover:bg-[#3BC7F5]/20 border border-[#1a2f4d] hover:border-[#3BC7F5] rounded-xl text-sm text-[#D8E2F0] transition-all duration-300"
            >
              Export Report
            </button>
            <button 
              className="flex-1 py-3 px-4 rounded-xl text-sm transition-all duration-300"
              style={{
                background: `linear-gradient(135deg, ${data.color}30, ${data.color}10)`,
                border: `1px solid ${data.color}50`,
                color: data.color
              }}
            >
              Apply Recommendations
            </button>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
