import { useMemo, useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ParcelMap } from '../components/map/ParcelMap';
import type {
  LandUseAssignment,
  Metrics,
  LandUseZone,
  SpatialOptimizationPlan,
} from '../types';

interface PlanGalleryPageProps {
  metrics: Metrics;
  simulationTime: number;
  zones: LandUseZone[];
  selectedRegion: string;
  generatedPlans: SpatialOptimizationPlan[];
  objectiveNames: string[];
  activePlanIndex: number;
  onActivePlanIndexChange: (index: number) => void;
}

const EMPTY_SCORES = new Map();

const LAND_USE_COLORS: Record<LandUseAssignment, string> = {
  residential: '#3BC7F5',
  commercial: '#FFB86C',
  industrial: '#ef4444',
  green: '#4FFFA7',
};

function computeMix(plan: SpatialOptimizationPlan): Record<LandUseAssignment, number> {
  const counts: Record<LandUseAssignment, number> = {
    residential: 0,
    commercial: 0,
    industrial: 0,
    green: 0,
  };
  for (const assignment of plan.assignments) {
    const label = assignment.use_label as LandUseAssignment;
    if (label in counts) {
      counts[label] += 1;
    }
  }
  const total = Math.max(1, plan.assignments.length);
  return {
    residential: (counts.residential / total) * 100,
    commercial: (counts.commercial / total) * 100,
    industrial: (counts.industrial / total) * 100,
    green: (counts.green / total) * 100,
  };
}

export function PlanGalleryPage({
  metrics,
  simulationTime,
  zones,
  selectedRegion,
  generatedPlans,
  objectiveNames,
  activePlanIndex,
  onActivePlanIndexChange,
}: PlanGalleryPageProps) {
  const [totalParcels, setTotalParcels] = useState(0);
  const selectedPlan =
    generatedPlans.length > 0
      ? generatedPlans[Math.min(activePlanIndex, generatedPlans.length - 1)]
      : null;

  const selectedPlanAssignments = useMemo(() => {
    const assignments = new Map<string, LandUseAssignment>();
    if (!selectedPlan) return assignments;
    for (const assignment of selectedPlan.assignments) {
      const label = assignment.use_label as LandUseAssignment;
      if (
        label === 'residential' ||
        label === 'commercial' ||
        label === 'industrial' ||
        label === 'green'
      ) {
        assignments.set(assignment.parcel_id, label);
      }
    }
    return assignments;
  }, [selectedPlan]);
  const mappedAssignmentsCount = selectedPlanAssignments.size;
  const selectedPlanAssignmentCount = selectedPlan?.assignments.length ?? 0;

  return (
    <DashboardLayout
      metrics={metrics}
      simulationTime={simulationTime}
      zones={zones}
      selectedRegion={selectedRegion}
    >
      <div
        className="flex-1 p-4 custom-scrollbar"
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: '1rem',
          minHeight: 0,
          height: '100%',
          overflowY: 'auto',
        }}
      >
        <div
          className="bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4"
          style={{ flex: '0 0 auto' }}
        >
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-lg text-[#D8E2F0]">Plan Gallery</h3>
              <p className="text-sm text-[#D8E2F0]/70">
                Browse generated plans, visualize allocations on map, and compare outcomes.
              </p>
            </div>
            <div className="text-xs text-[#D8E2F0]/70">Plans: {generatedPlans.length}</div>
          </div>

          {generatedPlans.length === 0 ? (
            <div className="rounded-xl border border-[#1a2f4d] bg-[#0B1E39] p-4 text-sm text-[#D8E2F0]/70">
              No plans yet. Generate plans from the Home page to view them here.
            </div>
          ) : (
            <div className="custom-scrollbar" style={{ overflowX: 'auto', paddingBottom: '0.25rem' }}>
              <div style={{ display: 'flex', gap: '0.75rem', minWidth: 'max-content' }}>
                {generatedPlans.map((plan, index) => {
                  const mix = computeMix(plan);
                  const isActive = index === activePlanIndex;
                  return (
                    <button
                      key={`plan-card-${index}`}
                      type="button"
                      onClick={() => onActivePlanIndexChange(index)}
                      style={{ width: 220, flex: '0 0 auto' }}
                      className={`w-52 shrink-0 text-left rounded-xl border p-3 transition-all ${
                        isActive
                          ? 'border-[#4FFFA7] bg-[#4FFFA7]/10 shadow-[0_0_20px_rgba(79,255,167,0.2)]'
                          : 'border-[#1a2f4d] bg-[#0B1E39] hover:border-[#3BC7F5]/50'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-[#D8E2F0]">Plan {index + 1}</span>
                        <span className="text-[11px] text-[#3BC7F5]">rank {plan.rank}</span>
                      </div>
                      <div className="mt-2 grid grid-cols-2 gap-1 text-[11px] text-[#D8E2F0]/80">
                        <span>Res {mix.residential.toFixed(0)}%</span>
                        <span>Com {mix.commercial.toFixed(0)}%</span>
                        <span>Ind {mix.industrial.toFixed(0)}%</span>
                        <span>Green {mix.green.toFixed(0)}%</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <div
          style={{
            display: 'flex',
            gap: '1rem',
            flex: '1 1 auto',
            minHeight: 0,
            alignItems: 'stretch',
          }}
        >
          <div
            className="bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4"
            style={{
              display: 'flex',
              flexDirection: 'column',
              flex: '2 1 0%',
              minWidth: 0,
              minHeight: 0,
            }}
          >
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-sm font-semibold text-[#4FFFA7]">Plan Map Visualization</h4>
              <div className="text-xs text-[#D8E2F0]/70">
                Total parcels loaded: {totalParcels} | mapped assignments: {mappedAssignmentsCount}/
                {selectedPlanAssignmentCount}
              </div>
            </div>
            <div
              className="relative border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]"
              style={{
                flex: '1 1 auto',
                minHeight: 420,
                height: '100%',
              }}
            >
              <ParcelMap
                geoJsonUrl="/parcels_env_risk_clipped.geojson"
                scoresById={EMPTY_SCORES}
                colorMode="land_use_plan"
                landUsePlanByParcel={selectedPlanAssignments}
                selectedParcelIds={Array.from(selectedPlanAssignments.keys())}
                onTotalParcelsCount={setTotalParcels}
                autoFitToData={true}
              />
              <div className="absolute bottom-3 left-3 rounded-lg border border-[#1a2f4d] bg-[#0B1E39]/90 px-3 py-2 text-[11px]">
                <div className="text-[#D8E2F0]/80 mb-1">Land-Use Legend</div>
                {(['residential', 'commercial', 'industrial', 'green'] as LandUseAssignment[]).map(
                  (label) => (
                    <div key={label} className="flex items-center gap-2 text-[#D8E2F0]/75">
                      <span
                        className="inline-block w-3 h-3 rounded-sm"
                        style={{ backgroundColor: LAND_USE_COLORS[label] }}
                      />
                      <span className="capitalize">{label}</span>
                    </div>
                  )
                )}
              </div>
            </div>
          </div>

          <div
            className="bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4 custom-scrollbar"
            style={{
              flex: '1 1 360px',
              minWidth: 320,
              maxWidth: 460,
              minHeight: 420,
              overflowY: 'auto',
            }}
          >
            <h4 className="text-sm font-semibold text-[#3BC7F5] mb-3">Plan Comparison Dashboard</h4>
            {generatedPlans.length === 0 ? (
              <p className="text-sm text-[#D8E2F0]/70">No plans available to compare.</p>
            ) : (
              <div className="space-y-3">
                {generatedPlans.map((plan, index) => {
                  const mix = computeMix(plan);
                  const objectiveTotal = plan.objectives.reduce((sum, value) => sum + value, 0);
                  const isActive = index === activePlanIndex;

                  return (
                    <div
                      key={`compare-${index}`}
                      className={`rounded-xl border p-3 ${
                        isActive ? 'border-[#4FFFA7] bg-[#4FFFA7]/10' : 'border-[#1a2f4d] bg-[#0B1E39]'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <button
                          type="button"
                          onClick={() => onActivePlanIndexChange(index)}
                          className="text-sm font-semibold text-[#D8E2F0] hover:text-[#4FFFA7]"
                        >
                          Plan {index + 1}
                        </button>
                        <span className="text-[11px] text-[#D8E2F0]/70">
                          rank {plan.rank} | crowd {plan.crowding_distance.toFixed(2)}
                        </span>
                      </div>

                      <div className="grid grid-cols-2 gap-y-1 text-[11px] text-[#D8E2F0]/80 mb-2">
                        <span>Residential</span><span className="text-right">{mix.residential.toFixed(1)}%</span>
                        <span>Commercial</span><span className="text-right">{mix.commercial.toFixed(1)}%</span>
                        <span>Industrial</span><span className="text-right">{mix.industrial.toFixed(1)}%</span>
                        <span>Green</span><span className="text-right">{mix.green.toFixed(1)}%</span>
                      </div>

                      <div className="text-[11px] text-[#3BC7F5] mb-1">
                        Objective Total: {objectiveTotal.toFixed(4)}
                      </div>

                      <div className="space-y-1 text-[10px] text-[#D8E2F0]/65">
                        {plan.objectives.map((value, objectiveIndex) => (
                          <div key={objectiveIndex} className="flex items-center justify-between">
                            <span>{objectiveNames[objectiveIndex] || `objective_${objectiveIndex}`}</span>
                            <span>{value.toFixed(4)}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
