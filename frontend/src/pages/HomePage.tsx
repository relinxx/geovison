import { useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import ParcelGenerator from '../components/ParcelGenerator';
import { ParcelColoring } from '../components/ParcelColoring';
import { SuitabilityLegend } from '../components/SuitabilityLegend';
import { ParcelHoverTooltip } from '../components/ParcelHoverTooltip';
import { Metrics, LandUseZone, Parcel, ParcelSuitabilityScores, PlanningParameters, LandUseAssignment } from '../types';
import { getSuitabilityScores } from '../utils/api';
import { convertParcelsToGeoJSON } from '../utils/geojson';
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

type ColorMode = 'residential' | 'commercial' | 'industrial' | 'green' | 'best' | 'dominant' | 'land_use_plan';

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
  const [colorMode, setColorMode] = useState<ColorMode>('dominant'); // D3: Default to dominant mode
  const [isLoadingScores, setIsLoadingScores] = useState(false);
  const [svgElementId, setSvgElementId] = useState<string>('');
  // Planning parameters state
  const [planningParams, setPlanningParams] = useState<PlanningParameters | undefined>(undefined);
  // Per-parcel planning parameters
  const [parcelParams, setParcelParams] = useState<Map<string, PlanningParameters>>(new Map());
  // Land use plan assignments
  const [landUsePlan, setLandUsePlan] = useState<Map<string, LandUseAssignment>>(new Map());
  const [isGeneratingPlan, setIsGeneratingPlan] = useState(false);

  // D2: Fetch suitability scores from backend
  const handlePredictSuitability = async () => {
    if (parcels.length === 0) {
      toast.error('No parcels available. Please wait for parcels to load.');
      return;
    }

    setIsLoadingScores(true);
    try {
      // Convert parcels to GeoJSON format with planning parameters
      const geojson = convertParcelsToGeoJSON(parcels, planningParams);

      // Call backend API
      const response = await getSuitabilityScores(geojson);

      // Extract scores from response and create a Map
      const scoresMap = new Map<string, ParcelSuitabilityScores>();
      response.features.forEach((feature) => {
        const props = feature.properties;
        if (props.residential !== undefined) {
          scoresMap.set(feature.id, {
            residential: props.residential || 0,
            commercial: props.commercial || 0,
            industrial: props.industrial || 0,
            green: props.green || 0,
          });
        }
      });

      setSuitabilityScores(scoresMap);
      toast.success(`Suitability scores loaded for ${scoresMap.size} parcels`);
    } catch (error) {
      console.error('Failed to fetch suitability scores:', error);
      toast.error(
        `Failed to fetch suitability scores: ${error instanceof Error ? error.message : 'Unknown error'}`
      );
    } finally {
      setIsLoadingScores(false);
    }
  };

  // Handle per-parcel parameter changes
  const handleParcelParamsChange = (parcelId: string, params: PlanningParameters) => {
    setParcelParams((prev) => {
      const newMap = new Map(prev);
      newMap.set(parcelId, params);
      return newMap;
    });

    // Update the parcel in the parcels array
    onParcelsChange(
      parcels.map((p) =>
        p.id === parcelId ? { ...p, planningParams: params } : p
      )
    );
  };

  // Generate optimized land use plan
  const handleGenerateLandUsePlan = async () => {
    if (parcels.length === 0) {
      toast.error('No parcels available. Please wait for parcels to load.');
      return;
    }

    setIsGeneratingPlan(true);
    try {
      // Convert parcels to GeoJSON with per-parcel parameters
      const parcelsWithParams = parcels.map((p) => ({
        ...p,
        planningParams: parcelParams.get(p.id) || planningParams,
      }));
      const geojson = convertParcelsToGeoJSON(parcelsWithParams, planningParams);

      // Call backend API
      const response = await getSuitabilityScores(geojson);

      // Store suitability scores and determine land use assignment
      const scoresMap = new Map<string, ParcelSuitabilityScores>();
      const planMap = new Map<string, LandUseAssignment>();
      
      response.features.forEach((feature) => {
        const props = feature.properties;
        if (props.residential !== undefined) {
          const scores: ParcelSuitabilityScores = {
            residential: props.residential || 0,
            commercial: props.commercial || 0,
            industrial: props.industrial || 0,
            green: props.green || 0,
          };

          // Store scores for tooltip display
          scoresMap.set(feature.id, scores);

          // Find the land use type with highest score
          const maxEntry = Object.entries(scores).reduce((max, [key, value]) =>
            value > max[1] ? [key, value] : max
          );

          planMap.set(feature.id, maxEntry[0] as LandUseAssignment);
        }
      });

      // Update both scores and land use plan
      setSuitabilityScores(scoresMap);
      setLandUsePlan(planMap);
      setColorMode('land_use_plan');
      toast.success(`Land use plan generated for ${planMap.size} parcels`);
    } catch (error) {
      console.error('Failed to generate land use plan:', error);
      toast.error(
        `Failed to generate land use plan: ${error instanceof Error ? error.message : 'Unknown error'}`
      );
    } finally {
      setIsGeneratingPlan(false);
    }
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
          {/* Generate Land Use Plan Button - Prominently displayed at the top */}
          <div className="mb-4 pb-4 border-b border-[#1a2f4d]">
            <button
              onClick={handleGenerateLandUsePlan}
              disabled={isGeneratingPlan || parcels.length === 0}
              className="w-full px-6 py-4 bg-[#3BC7F5] text-[#0A1630] rounded-xl font-bold text-lg hover:bg-[#4FFFA7] disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 shadow-[0_0_20px_rgba(59,199,245,0.4)] hover:shadow-[0_0_30px_rgba(79,255,167,0.6)]"
              style={{ 
                display: 'block',
                position: 'relative',
                zIndex: 10,
                minHeight: '56px',
                cursor: (isGeneratingPlan || parcels.length === 0) ? 'not-allowed' : 'pointer'
              }}
            >
              {isGeneratingPlan ? 'Generating Plan...' : 'Generate Land Use Plan'}
            </button>
            <p className="text-xs text-[#D8E2F0]/70 mt-3 text-center">
              Hover over parcels to edit planning parameters. Click to generate an optimized land use plan.
            </p>
          </div>

          <h3 className="text-lg text-[#D8E2F0] mb-1">Parcel Selection</h3>
          <p className="text-sm text-[#D8E2F0]/70 mb-4">
            Click parcels below to select or deselect. Selected parcels will be highlighted and tracked.
          </p>

          <div className="relative flex-1 min-h-0">
            <ParcelGenerator
              className="w-full h-full border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]"
              onParcelsChange={onParcelsChange}
              onSelectionChange={onParcelSelection}
              onSvgIdChange={setSvgElementId}
              hasSuitabilityScores={suitabilityScores.size > 0 || landUsePlan.size > 0}
            />
            
            {/* Parcel hover tooltips - show land use info when results are available, otherwise show parameter editor */}
            {svgElementId && parcels.map((parcel) => (
              <ParcelHoverTooltip
                key={parcel.id}
                parcel={parcel}
                svgId={svgElementId}
                onParamsChange={handleParcelParamsChange}
                defaultParams={planningParams}
                suitabilityScores={suitabilityScores.get(parcel.id)}
                landUseAssignment={landUsePlan.get(parcel.id)}
              />
            ))}
            
            {/* D2: Parcel coloring based on suitability scores or land use plan */}
            {svgElementId && (suitabilityScores.size > 0 || landUsePlan.size > 0) && (
              <ParcelColoring
                svgId={svgElementId}
                scores={suitabilityScores}
                colorMode={colorMode}
                landUsePlan={landUsePlan.size > 0 ? landUsePlan : undefined}
              />
            )}
          </div>

          {/* D2: Controls for predicting and viewing suitability scores */}
          <div className="mt-4 flex flex-col gap-3">
            <div className="flex items-center gap-3">
              <button
                onClick={handlePredictSuitability}
                disabled={isLoadingScores || parcels.length === 0}
                className="px-4 py-2 bg-[#4FFFA7] text-[#0A1630] rounded-lg font-semibold hover:bg-[#3BC7F5] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {isLoadingScores ? 'Loading Scores...' : 'Predict Suitability Scores'}
              </button>
              
              {suitabilityScores.size > 0 && (
                <div className="flex items-center gap-2">
                  <span className="text-sm text-[#D8E2F0]/70">Color by:</span>
                  <select
                    value={colorMode}
                    onChange={(e) => setColorMode(e.target.value as ColorMode)}
                    className="px-3 py-1 bg-[#0F1F3D] border border-[#1a2f4d] rounded text-[#D8E2F0] text-sm"
                  >
                    <option value="dominant">D3: Dominant Suitability</option>
                    <option value="best">Best Suitability</option>
                    <option value="residential">Residential</option>
                    <option value="commercial">Commercial</option>
                    <option value="industrial">Industrial</option>
                    <option value="green">Green Space</option>
                    {landUsePlan.size > 0 && (
                      <option value="land_use_plan">Land Use Plan</option>
                    )}
                  </select>
                </div>
              )}
            </div>
            
            {suitabilityScores.size > 0 && (
              <div className="text-xs text-[#D8E2F0]/60">
                {suitabilityScores.size} parcels colored by {colorMode === 'dominant' ? 'dominant' : colorMode} suitability
              </div>
            )}
          </div>
          
          {/* D3: Suitability Legend for dominant mode */}
          {suitabilityScores.size > 0 && colorMode === 'dominant' && (
            <SuitabilityLegend colorMode={colorMode} scores={suitabilityScores} />
          )}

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
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
