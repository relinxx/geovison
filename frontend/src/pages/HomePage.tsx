import { useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ParcelMap } from '../components/map/ParcelMap';
import { SuitabilityLegend } from '../components/SuitabilityLegend';
import { Metrics, LandUseZone, Parcel, ParcelSuitabilityScores, LandUseAssignment } from '../types';
import { toast } from 'sonner';

interface HomePageProps {
  metrics: Metrics;
  simulationTime: number;
  zones: LandUseZone[];
  selectedRegion: string;
  enabledLayers: string[];
  zoomLevel: number;
  onZoneSelect: (zoneId: string) => void;
  setZoomLevel: (zoom: number) => void;
  parcels: Parcel[];
  selectedParcels: string[];
  onParcelsChange: (parcels: Parcel[]) => void;
  onParcelSelection: (selectedIds: string[]) => void;
}

type ColorMode =
  | 'residential'
  | 'commercial'
  | 'industrial'
  | 'green'
  | 'best'
  | 'dominant'
  | 'land_use_plan'
  | 'environmental_risk';

export function HomePage({
  metrics,
  simulationTime,
  zones,
  selectedRegion,
  enabledLayers,
  zoomLevel,
  onZoneSelect,
  setZoomLevel,
  parcels,
  selectedParcels,
  onParcelsChange,
  onParcelSelection,
}: HomePageProps) {
  // D2/D3: State for suitability scores and color mode
  const [suitabilityScores, setSuitabilityScores] = useState<
    Map<string, ParcelSuitabilityScores>
  >(new Map());
  const [colorMode, setColorMode] = useState<ColorMode>('environmental_risk');
  // Land use plan assignments
  const [landUsePlan, setLandUsePlan] = useState<Map<string, LandUseAssignment>>(new Map());
  const [isGeneratingPlan, setIsGeneratingPlan] = useState(false);
  const [selectedParcelApn, setSelectedParcelApn] = useState<string | null>(null);
  const [selectedParcelProps, setSelectedParcelProps] = useState<any | null>(null);

  // Generate optimized land use plan
  const handleGenerateLandUsePlan = async () => {
    toast.info('Land use plan generation is not yet wired for the map-based parcels.');
  };
  return (
    <DashboardLayout
      metrics={metrics}
      simulationTime={simulationTime}
      zones={zones}
      selectedRegion={selectedRegion}
    >
      <div className="flex-1 flex flex-col h-full">
        <div className="bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4 shadow-[0_0_30px_rgba(0,0,0,0.3)] h-full flex flex-col" style={{ position: 'relative', zIndex: 1 }}>
          {/* Land use planning controls are temporarily hidden while focusing on env-risk visualization. */}

          <h3 className="text-lg text-[#D8E2F0] mb-1">Parcel Selection</h3>
          <p className="text-sm text-[#D8E2F0]/70 mb-4">
            Click parcels below to select or deselect. Selected parcels will be highlighted and tracked.
          </p>

          <div className="relative flex-1 min-h-0">
            <div className="w-full h-full border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]">
              <ParcelMap
                geoJsonUrl="/parcels_env_risk_clipped.geojson"
                scoresById={suitabilityScores}
                colorMode={colorMode as any}
                onParcelSelect={(apn, props) => {
                  setSelectedParcelApn(apn);
                  setSelectedParcelProps(props);
                }}
              />
            </div>
          </div>

          {/* Color-mode controls are temporarily hidden while using precomputed env-agent risk directly. */}

          <div className="mt-4">
            <div className="flex flex-wrap gap-4 text-sm text-[#D8E2F0]/80">
              <span>
                Total Parcels:{' '}
                <span className="text-[#4FFFA7] font-semibold">{parcels.length || '--'}</span>
              </span>
              <span>
                Selected:{' '}
                <span className="text-[#3BC7F5] font-semibold">{selectedParcels.length}</span>
              </span>
            </div>

            {selectedParcels.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {selectedParcels.map((id) => (
                  <span
                    key={id}
                    className="px-3 py-1 text-xs rounded-lg border border-[#4FFFA7]/30 bg-[#4FFFA7]/10 text-[#4FFFA7]"
                  >
                    {id}
                  </span>
                ))}
              </div>
            )}

            {selectedParcelApn && selectedParcelProps && (
              <div className="mt-4 p-3 rounded-xl bg-[#0B1E39] border border-[#1a2f4d] text-xs text-[#D8E2F0]/80">
                <div className="font-semibold text-[#4FFFA7] mb-1">Selected Parcel</div>
                <div>APN: <span className="text-[#3BC7F5] font-mono">{selectedParcelApn}</span></div>
                <div className="mt-1 grid grid-cols-2 gap-x-4 gap-y-1">
                  <span>Rule risk: {selectedParcelProps.rule_risk_score ?? '—'}</span>
                  <span>XGB risk: {selectedParcelProps.xgb_risk_score ?? '—'}</span>
                  <span>Flood: {selectedParcelProps.has_flood ? 'Yes' : 'No'}</span>
                  <span>Fault: {selectedParcelProps.has_fault ? 'Yes' : 'No'}</span>
                  <span>Liquefaction: {selectedParcelProps.has_liquefaction ? 'Yes' : 'No'}</span>
                  <span>Steep slope: {selectedParcelProps.is_steep ? 'Yes' : 'No'}</span>
                  <span>Fire zone: {selectedParcelProps.is_fire_zone ? 'Yes' : 'No'}</span>
                  <span>ESA: {selectedParcelProps.in_esa ? 'Yes' : 'No'}</span>
                  <span>MSCP: {selectedParcelProps.in_mscp ? 'Yes' : 'No'}</span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
