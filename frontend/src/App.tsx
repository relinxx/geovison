import React, { useState } from 'react';
import { MainLayout } from './layouts/MainLayout';
import { HomePage } from './pages/HomePage';
import { PlaceholderPage } from './pages/PlaceholderPage';
import { LayersPage } from './pages/LayersPage';
import { AgentDetailPanel } from './components/AgentDetailPanel';
import { Toaster } from './components/ui/sonner';
import { Layers, Users, Shield, Settings } from 'lucide-react';
import { useSimulation } from './hooks/useSimulation';
import { useMapControls } from './hooks/useMapControls';
import { generateInitialZones } from './utils/simulation';
import { ViewType, Metrics, Parcel } from './types';

const INITIAL_METRICS: Metrics = {
  population: 5842,
  traffic: 75,
  zoning: 92,
  environmental: 3.2,
  greenArea: 68,
};

export default function App() {
  const [activeView, setActiveView] = useState<ViewType>('home');
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const [selectedRegion] = useState<string>('Downtown District');
  const [selectedParcels, setSelectedParcels] = useState<string[]>([]);
  const [parcels, setParcels] = useState<Parcel[]>([]);

  const initialZones = generateInitialZones();

  const {
    metrics,
    zones,
    simulationTime,
    setZones,
  } = useSimulation(INITIAL_METRICS, initialZones);

  const {
    zoomLevel,
    enabledLayers,
    setZoomLevel,
    toggleLayer,
    selectZone,
  } = useMapControls(initialZones);

  const handleZoneSelect = (zoneId: string) => {
    setZones((prev) => selectZone(zoneId, prev));
  };


  const children = (
    <>
      <Toaster />

      {activeView === 'home' && (
        <HomePage
          metrics={metrics}
          simulationTime={simulationTime}
          zones={zones}
          selectedRegion={selectedRegion}
          enabledLayers={enabledLayers}
          zoomLevel={zoomLevel}
          onZoneSelect={handleZoneSelect}
          setZoomLevel={setZoomLevel}
          parcels={parcels}
          selectedParcels={selectedParcels}
          onParcelsChange={setParcels}
          onParcelSelection={setSelectedParcels}
        />
      )}

      {activeView === 'layers' && (
        <LayersPage
          metrics={metrics}
          simulationTime={simulationTime}
          zones={zones}
          selectedRegion={selectedRegion}
        />
      )}

      {activeView === 'agents' && (
        <PlaceholderPage
          icon={Users}
          title="AI Agents View"
          description="Configure and monitor AI agents"
          color="#3BC7F5"
        />
      )}

      {activeView === 'constraints' && (
        <PlaceholderPage
          icon={Shield}
          title="Constraints View"
          description="View and manage planning constraints"
          color="#FFB86C"
        />
      )}

      {activeView === 'settings' && (
        <PlaceholderPage
          icon={Settings}
          title="Settings View"
          description="Configure dashboard settings"
          color="#9D4EDD"
        />
      )}

      {/* Agent Detail Modal */}
      {selectedAgent && (
        <AgentDetailPanel
          agent={selectedAgent}
          onClose={() => setSelectedAgent(null)}
          metrics={metrics}
          zones={zones}
          enabledLayers={enabledLayers}
        />
      )}
    </>
  );

  return (
    <MainLayout activeView={activeView} onViewChange={setActiveView} children={children}>
    </MainLayout>
  );
}
