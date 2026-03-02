import { useEffect, useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ParcelMap } from '../components/map/ParcelMap';
import { SuitabilityLegend } from '../components/SuitabilityLegend';
import { ParcelInfoSidebar } from '../components/sidebar/ParcelInfoSidebar';
import { ParcelControlsSidebar } from '../components/sidebar/ParcelControlsSidebar';
import type { SpatialGenerateResponse, LandUsePlanGeoJSON } from '../types';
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
  const [totalParcels, setTotalParcels] = useState<number>(0);
  const [showPlanOverlays, setShowPlanOverlays] = useState(false);
  const [allParcelsData, setAllParcelsData] = useState<any | null>(null);
  const [spatialOverlayData, setSpatialOverlayData] = useState<SpatialGenerateResponse | null>(null);
  const [landUsePlanOverlay, setLandUsePlanOverlay] = useState<LandUsePlanGeoJSON | null>(null);
  const [landUseJobId, setLandUseJobId] = useState<string | null>(null);
  const [landUseSelectedPlanId, setLandUseSelectedPlanId] = useState<string | null>(null);
  const [layoutOverlayLayers, setLayoutOverlayLayers] = useState<Record<string, any> | null>(null);
  const [layoutLayerVisibility, setLayoutLayerVisibility] = useState<Record<string, boolean> | null>(null);

  useEffect(() => {
    fetch('/parcels_env_risk_clipped.geojson')
      .then((res) => res.json())
      .then((json) => setAllParcelsData(json))
      .catch(() => setAllParcelsData(null));
  }, []);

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
        <div className="flex-1 flex gap-4 h-full">
          {/* Controls Sidebar (Left) */}
          <ParcelControlsSidebar
            showPlanOverlays={showPlanOverlays}
            onTogglePlanOverlays={setShowPlanOverlays}
            totalParcels={totalParcels}
            selectedParcels={selectedParcels}
            allParcelsData={allParcelsData}
            onSpatialResult={(result: SpatialGenerateResponse) => {
              setSpatialOverlayData(result);
              toast.success('Spatial operation completed', {
                description: `Generated ${result?.features?.length || 0} features`,
                duration: 3000,
              });
            }}
            onClearSpatialOverlay={() => setSpatialOverlayData(null)}
            onLandUsePlanSelect={(planGeoJSON) => {
              setLandUsePlanOverlay(planGeoJSON);
              toast.success('Land use plan loaded', {
                description: `Plan with ${planGeoJSON.features.length} parcels displayed`,
                duration: 3000,
              });
            }}
            onLandUseJobContextChange={(jobId, planId) => {
              setLandUseJobId(jobId);
              setLandUseSelectedPlanId(planId);
              setLayoutOverlayLayers(null);
              setLayoutLayerVisibility(null);
            }}
            landUseJobId={landUseJobId}
            landUsePlanId={landUseSelectedPlanId}
            onLayoutLoaded={(layers) => {
              setLayoutOverlayLayers(layers);
              toast.success('Layout loaded', {
                description: `Layers: ${Object.keys(layers || {}).length}`,
                duration: 3000,
              });
            }}
            onLayoutLayerVisibilityChange={(visibility) => {
              setLayoutLayerVisibility(visibility);
            }}
          />

          {/* Main Content Area - Map */}
          <div className="flex-1 bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4 shadow-[0_0_30px_rgba(0,0,0,0.3)] flex flex-col" style={{ position: 'relative', zIndex: 1 }}>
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
                    
                    // Show toast notification
                    toast.success(`Parcel ${apn} selected`, {
                      description: 'Parcel details are now available in the sidebar',
                      duration: 3000,
                    });
                    
                    // Update selected parcels list
                    if (!selectedParcels.includes(apn)) {
                      onParcelSelection([...selectedParcels, apn]);
                    }
                  }}
                  showPlanOverlays={showPlanOverlays}
                  showSpatialOverlay={!!spatialOverlayData || !!landUsePlanOverlay}
                  spatialOverlayData={spatialOverlayData || (landUsePlanOverlay as any)}
                  layoutOverlayLayers={layoutOverlayLayers}
                  layoutLayerVisibility={layoutLayerVisibility}
                  onTotalParcelsCount={(count) => {
                    setTotalParcels(count);
                  }}
                />
              </div>
            </div>
          </div>

          {/* Parcel Info Sidebar (Right) */}
          <ParcelInfoSidebar apn={selectedParcelApn} properties={selectedParcelProps} />
        </div>
      </div>
    </DashboardLayout>
  );
}
