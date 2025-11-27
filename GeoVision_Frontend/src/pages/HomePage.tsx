import { DashboardLayout } from '../layouts/DashboardLayout';
import { MapPanel } from '../components/map/MapPanel';
import { Metrics, LandUseZone, SimulationSpeed } from '../types';

interface HomePageProps {
  metrics: Metrics;
  simulationTime: number;
  zones: LandUseZone[];
  selectedRegion: string;
  selectedAgent: string | null;
  enabledLayers: string[];
  simulationSpeed: SimulationSpeed;
  isPlaying: boolean;
  zoomLevel: number;
  onOptimization: () => void;
  onAgentSelect: (agent: string | null) => void;
  onLayerToggle: (layerId: string) => void;
  onZoneSelect: (zoneId: string) => void;
  setSimulationSpeed: (speed: SimulationSpeed) => void;
  setIsPlaying: (playing: boolean) => void;
  setZoomLevel: (zoom: number) => void;
}

export function HomePage({
  metrics,
  simulationTime,
  zones,
  selectedRegion,
  selectedAgent,
  enabledLayers,
  simulationSpeed,
  isPlaying,
  zoomLevel,
  onOptimization,
  onAgentSelect,
  onLayerToggle,
  onZoneSelect,
  setSimulationSpeed,
  setIsPlaying,
  setZoomLevel,
}: HomePageProps) {
  return (
    <DashboardLayout
      metrics={metrics}
      simulationTime={simulationTime}
      zones={zones}
      selectedRegion={selectedRegion}
      selectedAgent={selectedAgent}
      enabledLayers={enabledLayers}
      onOptimization={onOptimization}
      onAgentSelect={onAgentSelect}
      onLayerToggle={onLayerToggle}
    >
      <MapPanel
        simulationSpeed={simulationSpeed}
        setSimulationSpeed={setSimulationSpeed}
        isPlaying={isPlaying}
        setIsPlaying={setIsPlaying}
        zones={zones}
        onZoneSelect={onZoneSelect}
        enabledLayers={enabledLayers}
        simulationTime={simulationTime}
        zoomLevel={zoomLevel}
        setZoomLevel={setZoomLevel}
      />
    </DashboardLayout>
  );
}
