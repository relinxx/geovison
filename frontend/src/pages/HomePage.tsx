import { useEffect, useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ParcelMap } from '../components/map/ParcelMap';
import { ParcelInfoSidebar } from '../components/sidebar/ParcelInfoSidebar';
import { SpatialPlannerSidebar } from '../components/sidebar/SpatialPlannerSidebar';
import {
  Metrics,
  LandUseZone,
  Parcel,
  ParcelSuitabilityScores,
  LandUseAssignment,
  LandUseMixTargets,
  SpatialOptimizationPlan,
} from '../types';
import { toast } from 'sonner';
import { apiClient } from '../utils/api';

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
  generatedPlans: SpatialOptimizationPlan[];
  objectiveNames: string[];
  activePlanIndex: number;
  onActivePlanIndexChange: (index: number) => void;
  onPlansGenerated: (plans: SpatialOptimizationPlan[], objectiveNames: string[]) => void;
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
  generatedPlans,
  objectiveNames,
  activePlanIndex,
  onActivePlanIndexChange,
  onPlansGenerated,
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
  const [allMapFeatures, setAllMapFeatures] = useState<any[]>([]);
  const [selectedFeatureById, setSelectedFeatureById] = useState<Map<string, any>>(new Map());
  const [mixTargets, setMixTargets] = useState<LandUseMixTargets>({
    residential: 35,
    commercial: 25,
    industrial: 20,
    green: 20,
  });
  const [numOutputPlans, setNumOutputPlans] = useState<number>(5);
  const [plannerErrorMessage, setPlannerErrorMessage] = useState<string | null>(null);

  const normalizeTargetMix = (mix: LandUseMixTargets): Record<string, number> => {
    const total = mix.residential + mix.commercial + mix.industrial + mix.green;
    const safeTotal = total > 0 ? total : 1;
    return {
      residential: mix.residential / safeTotal,
      commercial: mix.commercial / safeTotal,
      industrial: mix.industrial / safeTotal,
      green: mix.green / safeTotal,
    };
  };

  const extractFeatureParcelId = (feature: any): string => {
    const props = feature?.properties || {};
    const candidates = [
      props.APN,
      props.apn,
      props.parcel_id,
      props.parcelId,
      props.PARCELID,
      props.PARNO,
      props.id,
      props.OBJECTID,
      feature?.id,
    ];
    for (const value of candidates) {
      if (value !== null && value !== undefined) {
        const id = String(value).trim();
        if (id) return id;
      }
    }
    return '';
  };

  useEffect(() => {
    setSelectedFeatureById((prev) => {
      if (prev.size === 0) {
        return prev;
      }

      const selectedSet = new Set(selectedParcels);
      const next = new Map<string, any>();
      for (const [parcelId, feature] of prev.entries()) {
        if (selectedSet.has(parcelId)) {
          next.set(parcelId, feature);
        }
      }

      if (next.size === prev.size) {
        return prev;
      }
      return next;
    });
  }, [selectedParcels]);

  // Generate optimized land use plan
  const handleGenerateLandUsePlan = async () => {
    if (selectedParcels.length === 0) {
      const message = 'Select at least one parcel before generating plans.';
      setPlannerErrorMessage(message);
      toast.error(message);
      return;
    }

    const selectedFeaturesFromClicks = selectedParcels
      .map((parcelId) => selectedFeatureById.get(parcelId))
      .filter((feature): feature is any => Boolean(feature));

    const selectedParcelSet = new Set(selectedParcels);
    const selectedFeaturesFromMapData = allMapFeatures.filter((feature) =>
      selectedParcelSet.has(extractFeatureParcelId(feature))
    );

    const selectedFeatureMap = new Map<string, any>();
    for (const feature of selectedFeaturesFromMapData) {
      const parcelId = extractFeatureParcelId(feature);
      if (parcelId) {
        selectedFeatureMap.set(parcelId, feature);
      }
    }
    for (const feature of selectedFeaturesFromClicks) {
      const parcelId = extractFeatureParcelId(feature);
      if (parcelId && !selectedFeatureMap.has(parcelId)) {
        selectedFeatureMap.set(parcelId, feature);
      }
    }
    const selectedFeatures = Array.from(selectedFeatureMap.values());

    if (selectedFeatures.length === 0) {
      const message =
        'Selected parcels are missing geometry in the current map state. Re-select parcels and try again.';
      setPlannerErrorMessage(message);
      toast.error(message);
      return;
    }

    const parcelCount = selectedFeatures.length;
    if (parcelCount > 3000) {
      const message = `You selected ${parcelCount} parcels. Please reduce selection to 3000 or fewer for interactive planning.`;
      setPlannerErrorMessage(message);
      toast.error(message);
      return;
    }

    let effectivePopulationSize = 30;
    let effectiveGenerations = 20;
    let effectiveIncludeAdjacency = true;

    if (parcelCount > 1500) {
      effectivePopulationSize = 20;
      effectiveGenerations = 12;
      effectiveIncludeAdjacency = false;
    } else if (parcelCount > 800) {
      effectivePopulationSize = 24;
      effectiveGenerations = 14;
      effectiveIncludeAdjacency = false;
    } else if (parcelCount > 400) {
      effectivePopulationSize = 28;
      effectiveGenerations = 16;
      effectiveIncludeAdjacency = true;
    }

    if (parcelCount > 400) {
      toast.info(
        `Large run (${parcelCount} parcels): using ${effectivePopulationSize} population and ${effectiveGenerations} generations for faster response.`
      );
    }

    setIsGeneratingPlan(true);
    setPlannerErrorMessage(null);
    onPlansGenerated([], []);
    const debugRunId = `spatial-plan-${Date.now()}`;
    console.time(debugRunId);
    console.info('[SpatialPlanner] Starting optimization request', {
      selected_parcel_count: parcelCount,
      population_size: effectivePopulationSize,
      generations: effectiveGenerations,
      include_adjacency: effectiveIncludeAdjacency,
      num_output_plans: numOutputPlans,
    });

    try {
      const response = await apiClient.optimizeSpatialPlans({
        parcels: selectedFeatures,
        target_mix: normalizeTargetMix(mixTargets),
        num_output_plans: numOutputPlans,
        population_size: effectivePopulationSize,
        generations: effectiveGenerations,
        include_adjacency: effectiveIncludeAdjacency,
        adjacency_predicate: 'touches',
        debug: true,
        progress_every_generations: 10,
        interactive_mode: true,
      });
      console.info('[SpatialPlanner] Optimization response received', {
        request_id: response.settings?.request_id,
        elapsed_seconds: response.settings?.elapsed_seconds,
        plans: response.plans?.length,
      });
      if (!response.plans || response.plans.length === 0) {
        const noPlanMessage = 'Optimization completed but no plans were returned.';
        setPlannerErrorMessage(noPlanMessage);
        toast.error(noPlanMessage);
      }
      if (response.debug_timeline && response.debug_timeline.length > 0) {
        console.table(response.debug_timeline);
      }

      onPlansGenerated(response.plans, response.objective_names);
      if (response.plans.length > 0) {
        onActivePlanIndexChange(0);
      }

      // Keep first plan decoded in local map state for future map overlays/modes.
      const firstPlan = response.plans[0];
      if (firstPlan) {
        const nextPlan = new Map<string, LandUseAssignment>();
        for (const assignment of firstPlan.assignments) {
          const label = String(assignment.use_label).toLowerCase();
          if (
            label === 'residential' ||
            label === 'commercial' ||
            label === 'industrial' ||
            label === 'green'
          ) {
            nextPlan.set(assignment.parcel_id, label as LandUseAssignment);
          }
        }
        setLandUsePlan(nextPlan);
      }

      toast.success(`Generated ${response.plans.length} spatial plans.`);
      if (response.settings?.elapsed_seconds) {
        toast.info(`Optimization completed in ${response.settings.elapsed_seconds.toFixed(1)}s.`);
      }
      if (response.warnings && response.warnings.length > 0) {
        for (const warning of response.warnings) {
          toast.info(warning);
        }
      }
    } catch (error: any) {
      const message =
        typeof error?.message === 'string'
          ? error.message
          : 'Spatial plan generation failed';
      console.error('[SpatialPlanner] Optimization failed', error);
      setPlannerErrorMessage(message);
      toast.error(message);
    } finally {
      console.timeEnd(debugRunId);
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
        <div className="flex-1 flex gap-4 h-full">
          {/* Controls Sidebar (Left) */}
          <SpatialPlannerSidebar
            showPlanOverlays={showPlanOverlays}
            onTogglePlanOverlays={setShowPlanOverlays}
            totalParcels={totalParcels}
            selectedParcels={selectedParcels}
            mixTargets={mixTargets}
            onMixTargetChange={setMixTargets}
            numOutputPlans={numOutputPlans}
            onNumOutputPlansChange={setNumOutputPlans}
            onGeneratePlans={handleGenerateLandUsePlan}
            isGeneratingPlans={isGeneratingPlan}
            generatedPlans={generatedPlans}
            objectiveNames={objectiveNames}
            selectedPlanIndex={activePlanIndex}
            onSelectPlan={onActivePlanIndexChange}
            errorMessage={plannerErrorMessage}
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
                  selectedParcelIds={selectedParcels}
                  onParcelSelect={(apn, props, feature) => {
                    const alreadySelected = selectedParcels.includes(apn);
                    if (alreadySelected) {
                      onParcelSelection(selectedParcels.filter((id) => id !== apn));
                      setSelectedFeatureById((prev) => {
                        if (!prev.has(apn)) {
                          return prev;
                        }
                        const next = new Map(prev);
                        next.delete(apn);
                        return next;
                      });
                      if (selectedParcelApn === apn) {
                        setSelectedParcelApn(null);
                        setSelectedParcelProps(null);
                      }
                      toast.info(`Parcel ${apn} deselected`, {
                        duration: 2000,
                      });
                      return;
                    }

                    setSelectedParcelApn(apn);
                    setSelectedParcelProps(props);
                    onParcelSelection([...selectedParcels, apn]);
                    if (feature) {
                      setSelectedFeatureById((prev) => {
                        if (prev.get(apn) === feature) {
                          return prev;
                        }
                        const next = new Map(prev);
                        next.set(apn, feature);
                        return next;
                      });
                    }

                    toast.success(`Parcel ${apn} selected`, {
                      description: 'Parcel details are now available in the sidebar',
                      duration: 3000,
                    });
                  }}
                  showPlanOverlays={showPlanOverlays}
                  onFeaturesLoaded={setAllMapFeatures}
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
