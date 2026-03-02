import { useMemo } from 'react';
import { CheckSquare, Hash, Loader2, SlidersHorizontal, Sparkles, Square } from 'lucide-react';
import type { LandUseMixTargets, SpatialOptimizationPlan } from '../../types';

interface SpatialPlannerSidebarProps {
  showPlanOverlays: boolean;
  onTogglePlanOverlays: (checked: boolean) => void;
  totalParcels: number;
  selectedParcels: string[];
  mixTargets: LandUseMixTargets;
  onMixTargetChange: (next: LandUseMixTargets) => void;
  numOutputPlans: number;
  onNumOutputPlansChange: (value: number) => void;
  onGeneratePlans: () => void;
  isGeneratingPlans: boolean;
  generatedPlans: SpatialOptimizationPlan[];
  objectiveNames: string[];
  selectedPlanIndex: number;
  onSelectPlan: (index: number) => void;
  errorMessage?: string | null;
}

const MIX_KEYS: Array<keyof LandUseMixTargets> = [
  'residential',
  'commercial',
  'industrial',
  'green',
];

const MIX_LABELS: Record<keyof LandUseMixTargets, string> = {
  residential: 'Residential',
  commercial: 'Commercial',
  industrial: 'Industrial',
  green: 'Green',
};

function normalizeMix(mix: LandUseMixTargets): Record<keyof LandUseMixTargets, number> {
  const rawTotal =
    mix.residential + mix.commercial + mix.industrial + mix.green;
  const total = rawTotal > 0 ? rawTotal : 1;
  return {
    residential: (mix.residential / total) * 100,
    commercial: (mix.commercial / total) * 100,
    industrial: (mix.industrial / total) * 100,
    green: (mix.green / total) * 100,
  };
}

function computePlanMix(plan: SpatialOptimizationPlan): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const assignment of plan.assignments) {
    counts[assignment.use_label] = (counts[assignment.use_label] || 0) + 1;
  }
  const total = plan.assignments.length || 1;
  const pct: Record<string, number> = {};
  for (const [label, count] of Object.entries(counts)) {
    pct[label] = (count / total) * 100;
  }
  return pct;
}

export function SpatialPlannerSidebar({
  showPlanOverlays,
  onTogglePlanOverlays,
  totalParcels,
  selectedParcels,
  mixTargets,
  onMixTargetChange,
  numOutputPlans,
  onNumOutputPlansChange,
  onGeneratePlans,
  isGeneratingPlans,
  generatedPlans,
  objectiveNames,
  selectedPlanIndex,
  onSelectPlan,
  errorMessage,
}: SpatialPlannerSidebarProps) {
  const normalizedMix = useMemo(() => normalizeMix(mixTargets), [mixTargets]);

  return (
    <div className="w-80 bg-[#0B1E39] border-r border-[#1a2f4d] overflow-y-auto custom-scrollbar">
      <div className="p-6 space-y-6">
        <div className="pb-4 border-b border-[#1a2f4d]">
          <h2 className="text-lg font-semibold text-[#D8E2F0] flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-[#4FFFA7]" />
            Spatial Planner
          </h2>
          <p className="text-xs text-[#D8E2F0]/60 mt-2">
            Configure land-use mix targets and generate NSGA-II candidate plans.
          </p>
        </div>

        <div className="space-y-3">
          <label className="flex items-center gap-3 p-4 rounded-xl bg-[#0F1F3D] border border-[#1a2f4d] cursor-pointer hover:border-[#4FFFA7]/30 transition-all group">
            <div className="flex-shrink-0">
              {showPlanOverlays ? (
                <CheckSquare className="w-5 h-5 text-[#4FFFA7]" />
              ) : (
                <Square className="w-5 h-5 text-[#D8E2F0]/40 group-hover:text-[#D8E2F0]/60" />
              )}
            </div>
            <div className="flex-1">
              <div className="text-sm font-medium text-[#D8E2F0]">Show Plan Overlays</div>
              <div className="text-xs text-[#D8E2F0]/50 mt-0.5">
                Display plan overlay visualization
              </div>
            </div>
            <input
              type="checkbox"
              checked={showPlanOverlays}
              onChange={(e) => onTogglePlanOverlays(e.target.checked)}
              className="sr-only"
            />
          </label>
        </div>

        <div className="space-y-3">
          <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider">Statistics</h3>
          <div className="rounded-xl bg-gradient-to-br from-[#0F1F3D] to-[#0A1630] border border-[#1a2f4d] p-4">
            <div className="text-xs font-medium text-[#D8E2F0]/60 mb-1">Total Parcels</div>
            <div className="text-2xl font-bold text-[#4FFFA7]">{totalParcels || 0}</div>
          </div>
          <div className="rounded-xl bg-gradient-to-br from-[#0F1F3D] to-[#0A1630] border border-[#1a2f4d] p-4">
            <div className="text-xs font-medium text-[#D8E2F0]/60 mb-1">Selected</div>
            <div className="text-2xl font-bold text-[#3BC7F5]">{selectedParcels.length}</div>
          </div>
        </div>

        <div className="space-y-4">
          <div className="flex items-center gap-2 px-1">
            <SlidersHorizontal className="w-4 h-4 text-[#4FFFA7]" />
            <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider">
              Planning Mix Targets
            </h3>
          </div>

          {MIX_KEYS.map((key) => (
            <div key={key} className="rounded-lg border border-[#1a2f4d] bg-[#0F1F3D] p-3">
              <div className="flex items-center justify-between text-xs mb-2">
                <span className="text-[#D8E2F0]">{MIX_LABELS[key]}</span>
                <span className="text-[#4FFFA7] font-semibold">{normalizedMix[key].toFixed(1)}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={mixTargets[key]}
                onChange={(e) =>
                  onMixTargetChange({
                    ...mixTargets,
                    [key]: Number(e.target.value),
                  })
                }
                className="w-full accent-[#4FFFA7]"
              />
            </div>
          ))}

          <div className="rounded-lg border border-[#1a2f4d] bg-[#0F1F3D] p-3">
            <div className="flex items-center justify-between text-xs mb-2">
              <span className="text-[#D8E2F0]">K Plans</span>
              <span className="text-[#3BC7F5] font-semibold">{numOutputPlans}</span>
            </div>
            <input
              type="range"
              min={1}
              max={10}
              step={1}
              value={numOutputPlans}
              onChange={(e) => onNumOutputPlansChange(Number(e.target.value))}
              className="w-full accent-[#3BC7F5]"
            />
          </div>
        </div>

        <button
          type="button"
          onClick={onGeneratePlans}
          disabled={isGeneratingPlans || selectedParcels.length === 0}
          className="w-full h-11 rounded-xl bg-gradient-to-r from-[#4FFFA7] to-[#3BC7F5] text-[#0A1630] font-semibold disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
        >
          {isGeneratingPlans ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Generating Plans...
            </>
          ) : (
            'Generate Plans'
          )}
        </button>

        {errorMessage && (
          <div className="rounded-lg border border-[#ef4444]/50 bg-[#7f1d1d]/30 px-3 py-2 text-xs text-[#fecaca]">
            {errorMessage}
          </div>
        )}

        {generatedPlans.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider">
              Generated Plans ({generatedPlans.length})
            </h3>
            <div className="space-y-3 max-h-[40vh] overflow-y-auto custom-scrollbar pr-1">
              {generatedPlans.map((plan, index) => {
                const planMix = computePlanMix(plan);
                const isSelected = index === selectedPlanIndex;
                return (
                  <button
                    key={`${plan.rank}-${index}`}
                    type="button"
                    onClick={() => onSelectPlan(index)}
                    className={`w-full text-left rounded-xl border p-3 space-y-2 transition-all ${
                      isSelected
                        ? 'border-[#4FFFA7] bg-[#4FFFA7]/10'
                        : 'border-[#1a2f4d] bg-[#0F1F3D] hover:border-[#3BC7F5]/50'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-sm font-semibold text-[#D8E2F0]">Plan {index + 1}</div>
                      <div className="text-[11px] text-[#3BC7F5]">
                        rank {plan.rank} | crowd {plan.crowding_distance.toFixed(2)}
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-1 text-[11px]">
                      {MIX_KEYS.map((key) => (
                        <div key={key} className="text-[#D8E2F0]/80">
                          {MIX_LABELS[key]}: <span className="text-[#4FFFA7]">{(planMix[key] || 0).toFixed(1)}%</span>
                        </div>
                      ))}
                    </div>

                    <div className="space-y-1 text-[11px]">
                      {plan.objectives.map((value, objectiveIndex) => (
                        <div key={objectiveIndex} className="text-[#D8E2F0]/70">
                          {objectiveNames[objectiveIndex] || `objective_${objectiveIndex}`}:{' '}
                          <span className="text-[#3BC7F5]">{value.toFixed(4)}</span>
                        </div>
                      ))}
                    </div>

                    <div className="text-[11px] text-[#D8E2F0]/60">
                      Assignments: {plan.assignments.length}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {selectedParcels.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider flex items-center gap-1">
              <Hash className="w-3 h-3" />
              Selected Parcels
            </h3>
            <div className="space-y-2 max-h-48 overflow-y-auto custom-scrollbar pr-1">
              {selectedParcels.map((id) => (
                <div
                  key={id}
                  className="px-3 py-2 rounded-lg border border-[#4FFFA7]/30 bg-[#4FFFA7]/10 text-[#4FFFA7] font-mono text-xs"
                >
                  {id}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
