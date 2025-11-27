// Dashboard layout for home view
import { ReactNode } from 'react';
import { MetricsPanel } from '../components/panels/MetricsPanel';
import { ToolsPanel } from '../components/panels/ToolsPanel';
import { StatusBar } from '../components/navigation/StatusBar';
import { Metrics, LandUseZone } from '../types';

interface DashboardLayoutProps {
  metrics: Metrics;
  simulationTime: number;
  zones: LandUseZone[];
  selectedRegion: string;
  selectedAgent: string | null;
  enabledLayers: string[];
  onOptimization: () => void;
  onAgentSelect: (agent: string | null) => void;
  onLayerToggle: (layerId: string) => void;
  children: ReactNode;
}

export function DashboardLayout({
  metrics,
  simulationTime,
  zones,
  selectedRegion,
  selectedAgent,
  enabledLayers,
  onOptimization,
  onAgentSelect,
  onLayerToggle,
  children,
}: DashboardLayoutProps) {
  return (
    <>
      <MetricsPanel metrics={metrics} simulationTime={simulationTime} />
      <div className="flex-1 flex flex-col">
        {children}
        <StatusBar
          selectedRegion={selectedRegion}
          onOptimization={onOptimization}
          zones={zones}
        />
      </div>
      <ToolsPanel
        selectedAgent={selectedAgent}
        setSelectedAgent={onAgentSelect}
        enabledLayers={enabledLayers}
        toggleLayer={onLayerToggle}
      />
    </>
  );
}
