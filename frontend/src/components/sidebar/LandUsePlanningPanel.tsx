import { useState, useCallback, useEffect, useRef } from 'react';
import { MapPin, Loader2, Play, Download, AlertCircle, CheckCircle, XCircle } from 'lucide-react';
import { apiClient, API_BASE_URL, toWebSocketBaseUrl } from '../../utils/api';
import type { 
  LandUsePlanRequest, 
  LandUseResultResponse, 
  LandUseStatusResponse,
  LandUsePlanGeoJSON 
} from '../../types';

interface LandUsePlanningPanelProps {
  allParcelsData: any | null;
  disabled?: boolean;
  onPlanSelect?: (planGeoJSON: LandUsePlanGeoJSON, planId: string) => void;
  onJobContextChange?: (jobId: string | null, planId: string | null) => void;
}

type JobStatus = 'idle' | 'queued' | 'running' | 'completed' | 'failed';

export function LandUsePlanningPanel({
  allParcelsData,
  disabled = false,
  onPlanSelect,
  onJobContextChange
}: LandUsePlanningPanelProps) {
  // Parameters
  const [population, setPopulation] = useState(50);
  const [generations, setGenerations] = useState(50);
  const [plansToReturn, setPlansToReturn] = useState(3);
  const [mutationRate, setMutationRate] = useState(0.03);
  const [targetGreenFraction, setTargetGreenFraction] = useState(0.3);
  const [seed, setSeed] = useState<number | ''>('');
  const [strictZoning, setStrictZoning] = useState(false);

  // Job state
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<JobStatus>('idle');
  const [progress, setProgress] = useState<{ completed: number; total: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<LandUseResultResponse | null>(null);
  const [selectedPlanId, setSelectedPlanId] = useState<string | null>(null);
  const [liveUpdatesConnected, setLiveUpdatesConnected] = useState(false);
  
  // WebSocket for job updates (replaces REST polling)
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // ignore
      }
      wsRef.current = null;
    }

    setLiveUpdatesConnected(false);

    if (!jobId || status === 'completed' || status === 'failed' || status === 'idle') {
      return;
    }

    let isActive = true;

    const wsBase = toWebSocketBaseUrl(API_BASE_URL);
    const wsUrl = `${wsBase}/spatial/ws/${jobId}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      if (!isActive) return;
      setLiveUpdatesConnected(true);
    };

    ws.onclose = () => {
      if (!isActive) return;
      setLiveUpdatesConnected(false);
    };

    ws.onmessage = async (event) => {
      if (!isActive) return;
      
      try {
        const msg = JSON.parse(event.data);
        const msgType: string = msg?.type;
        const payload = msg?.payload || {};

        if (msgType === 'status') {
          const s = String(payload.status || '').toLowerCase() as JobStatus;
          if (s) setStatus(s);
          if (payload.progress) {
            setProgress({
              completed: payload.progress.completed_gen ?? 0,
              total: payload.progress.total_gen ?? 0,
            });
          }

          // If the job is already in a terminal state, fetch/show results immediately.
          if (s === 'completed') {
            try {
              const result = await apiClient.getLandUsePlanResult(jobId);
              if (isActive) setResults(result);
            } catch (e) {
              if (isActive) console.error('Error fetching result:', e);
            }
            try {
              ws.close();
            } catch {
              // ignore
            }
            return;
          }

          if (s === 'failed') {
            setError(payload.error || 'Optimization failed');
            try {
              ws.close();
            } catch {
              // ignore
            }
            return;
          }
        }

        if (msgType === 'progress') {
          const s = String(payload.status || '').toLowerCase() as JobStatus;
          if (s) setStatus(s);
          if (payload.progress) {
            setProgress({
              completed: payload.progress.completed_gen ?? 0,
              total: payload.progress.total_gen ?? 0,
            });
          }
        }

        if (msgType === 'completed') {
          setStatus('completed');
          if (payload.progress) {
            setProgress({
              completed: payload.progress.completed_gen ?? (progress?.total ?? 0),
              total: payload.progress.total_gen ?? (progress?.total ?? 0),
            });
          }
          try {
            const result = await apiClient.getLandUsePlanResult(jobId);
            if (isActive) setResults(result);
          } catch (e) {
            if (isActive) console.error('Error fetching result:', e);
          }
          try {
            ws.close();
          } catch {
            // ignore
          }
        }

        if (msgType === 'failed') {
          setStatus('failed');
          setError(payload.error || 'Optimization failed');
          try {
            ws.close();
          } catch {
            // ignore
          }
        }
      } catch (e) {
        console.error('Error handling WS message:', e);
      }
    };

    ws.onerror = () => {
      if (!isActive) return;
      setLiveUpdatesConnected(false);
      // Keep UI usable; user can refresh/retry.
      setError('WebSocket connection error. Please refresh and try again.');
    };

    return () => {
      isActive = false;
      setLiveUpdatesConnected(false);
      if (wsRef.current) {
        try {
          wsRef.current.close();
        } catch {
          // ignore
        }
        wsRef.current = null;
      }
    };
  }, [jobId, status]);

  const handleStartOptimization = useCallback(async () => {
    if (!allParcelsData) {
      setError('No parcels loaded. Please wait for parcels to load.');
      return;
    }

    setError(null);
    setStatus('queued');
    setProgress(null);
    setResults(null);
    setSelectedPlanId(null);
    onJobContextChange?.(null, null);

    try {
      const request: LandUsePlanRequest = {
        geojson: allParcelsData,
        population,
        generations,
        plans_to_return: plansToReturn,
        mutation_rate: mutationRate,
        target_green_fraction: targetGreenFraction,
        strict_zoning: strictZoning,
        use_cache: true,
        ...(seed !== '' && { seed: Number(seed) })
      };

      const response = await apiClient.createLandUsePlan(request);
      setJobId(response.job_id);
      onJobContextChange?.(response.job_id, null);

      const respStatus = String((response as any)?.status || '').toLowerCase() as JobStatus;
      if (respStatus === 'completed') {
        setStatus('completed');
        try {
          const result = await apiClient.getLandUsePlanResult(response.job_id);
          setResults(result);
        } catch (e) {
          console.error('Error fetching result:', e);
        }
      } else if (respStatus === 'failed') {
        setStatus('failed');
        setError('Optimization failed');
      } else {
        setStatus('queued');
      }
    } catch (e: any) {
      setError(e.message || 'Failed to start optimization');
      setStatus('failed');
    }
  }, [allParcelsData, population, generations, plansToReturn, mutationRate, targetGreenFraction, strictZoning, seed, onJobContextChange]);

  const handlePlanSelect = useCallback(async (planId: string) => {
    if (!jobId) return;
    
    setSelectedPlanId(planId);
    onJobContextChange?.(jobId, planId);
    
    try {
      const geojson = await apiClient.getLandUsePlanGeoJSON(jobId, planId);
      onPlanSelect?.(geojson, planId);
    } catch (e) {
      console.error('Error loading plan GeoJSON:', e);
    }
  }, [jobId, onPlanSelect, onJobContextChange]);

  const handleDownload = useCallback(async (planId: string) => {
    if (!jobId) return;
    
    try {
      const geojson = await apiClient.getLandUsePlanGeoJSON(jobId, planId);
      const blob = new Blob([JSON.stringify(geojson, null, 2)], { type: 'application/geo+json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${planId}.geojson`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      console.error('Error downloading plan:', e);
    }
  }, [jobId]);

  const canStart = !disabled && allParcelsData && status !== 'running' && status !== 'queued';

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <MapPin className="w-4 h-4 text-[#4FFFA7]" />
        <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider">
          Land Use Planning
        </h3>
      </div>

      {(status === 'queued' || status === 'running') && (
        <div className="flex items-center justify-between">
          <div className="text-xs text-[#D8E2F0]/70">
            Live updates
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span
              className={`inline-block w-2 h-2 rounded-full ${
                liveUpdatesConnected ? 'bg-[#4FFFA7]' : 'bg-[#D8E2F0]/30'
              }`}
            />
            <span className={liveUpdatesConnected ? 'text-[#4FFFA7]' : 'text-[#D8E2F0]/50'}>
              {liveUpdatesConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
        </div>
      )}

      <div className="rounded-xl bg-[#0F1F3D] border border-[#1a2f4d] p-4 space-y-4">
        {/* Parameters */}
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1">
            <label className="text-xs text-[#D8E2F0]/70">Population</label>
            <input
              type="number"
              min={10}
              max={500}
              value={population}
              onChange={(e) => setPopulation(Number(e.target.value))}
              disabled={disabled || status === 'running'}
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
            />
          </div>
          <div className="space-y-1">
            <label className="text-xs text-[#D8E2F0]/70">Generations</label>
            <input
              type="number"
              min={10}
              max={500}
              value={generations}
              onChange={(e) => setGenerations(Number(e.target.value))}
              disabled={disabled || status === 'running'}
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
            />
          </div>
          <div className="space-y-1">
            <label className="text-xs text-[#D8E2F0]/70">Plans (K)</label>
            <input
              type="number"
              min={1}
              max={50}
              value={plansToReturn}
              onChange={(e) => setPlansToReturn(Number(e.target.value))}
              disabled={disabled || status === 'running'}
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
            />
          </div>
          <div className="space-y-1">
            <label className="text-xs text-[#D8E2F0]/70">Mutation Rate</label>
            <input
              type="number"
              min={0}
              max={1}
              step={0.01}
              value={mutationRate}
              onChange={(e) => setMutationRate(Number(e.target.value))}
              disabled={disabled || status === 'running'}
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
            />
          </div>
        </div>

        <div className="space-y-1">
          <label className="text-xs text-[#D8E2F0]/70">Target Green %</label>
          <input
            type="range"
            min={0}
            max={100}
            value={Math.round(targetGreenFraction * 100)}
            onChange={(e) => setTargetGreenFraction(Number(e.target.value) / 100)}
            disabled={disabled || status === 'running'}
            className="w-full accent-[#4FFFA7]"
          />
          <div className="text-xs text-[#D8E2F0]/50 text-right">
            {Math.round(targetGreenFraction * 100)}%
          </div>
        </div>

        <div className="space-y-1">
          <label className="text-xs text-[#D8E2F0]/70">Random Seed (optional)</label>
          <input
            type="number"
            value={seed}
            onChange={(e) => setSeed(e.target.value === '' ? '' : Number(e.target.value))}
            placeholder="Random"
            disabled={disabled || status === 'running'}
            className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
          />
        </div>

        <label className="flex items-center gap-2 text-sm text-[#D8E2F0]/70">
          <input
            type="checkbox"
            checked={strictZoning}
            onChange={(e) => setStrictZoning(e.target.checked)}
            disabled={disabled || status === 'running'}
            className="accent-[#4FFFA7]"
          />
          Strict zoning (repair violations)
        </label>

        {/* Status / Error */}
        {error && (
          <div className="flex items-center gap-2 text-xs text-red-300 bg-red-900/20 p-3 rounded-lg">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            {error}
          </div>
        )}

        {status === 'queued' && (
          <div className="flex items-center gap-2 text-xs text-[#D8E2F0]/70">
            <Loader2 className="w-4 h-4 animate-spin" />
            Queued...
          </div>
        )}

        {status === 'running' && progress && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#D8E2F0]/70">Optimizing...</span>
              <span className="text-[#4FFFA7]">{progress.completed} / {progress.total}</span>
            </div>
            <div className="h-2 bg-[#1a2f4d] rounded-full overflow-hidden">
              <div 
                className="h-full bg-[#4FFFA7] transition-all duration-300"
                style={{ width: `${(progress.completed / progress.total) * 100}%` }}
              />
            </div>
          </div>
        )}

        {/* Run Button */}
        <button
          onClick={handleStartOptimization}
          disabled={!canStart}
          className={`w-full flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${
            canStart 
              ? 'bg-[#4FFFA7] text-[#0B1E39] hover:bg-[#4FFFA7]/90' 
              : 'bg-[#1a2f4d] text-[#D8E2F0]/50 cursor-not-allowed'
          }`}
        >
          {status === 'running' ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Running...
            </>
          ) : status === 'queued' ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Queued...
            </>
          ) : (
            <>
              <Play className="w-4 h-4" />
              Generate Plans
            </>
          )}
        </button>

        {/* Results */}
        {results && results.plans.length > 0 && (
          <div className="space-y-3 pt-4 border-t border-[#1a2f4d]">
            <h4 className="text-xs font-semibold text-[#4FFFA7]">
              Generated Plans ({results.plans.length})
            </h4>
            
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {results.plans.map((plan) => (
                <div
                  key={plan.plan_id}
                  onClick={() => handlePlanSelect(plan.plan_id)}
                  className={`p-3 rounded-lg border cursor-pointer transition-all ${
                    selectedPlanId === plan.plan_id
                      ? 'bg-[#4FFFA7]/10 border-[#4FFFA7]/50'
                      : 'bg-[#0B1E39] border-[#1a2f4d] hover:border-[#4FFFA7]/30'
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-[#D8E2F0]">
                      {plan.plan_id}
                    </span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDownload(plan.plan_id);
                      }}
                      className="p-1 text-[#D8E2F0]/50 hover:text-[#4FFFA7] transition-colors"
                      title="Download GeoJSON"
                    >
                      <Download className="w-4 h-4" />
                    </button>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="text-[#D8E2F0]/50">
                      Risk: <span className="text-[#D8E2F0]">{plan.kpis.risk_penalty.toFixed(1)}</span>
                    </div>
                    <div className="text-[#D8E2F0]/50">
                      Zoning: <span className="text-[#D8E2F0]">{plan.kpis.zoning_violations}</span>
                    </div>
                    <div className="text-[#D8E2F0]/50">
                      Frag: <span className="text-[#D8E2F0]">{plan.kpis.fragmentation}</span>
                    </div>
                    <div className="text-[#D8E2F0]/50">
                      Green: <span className="text-[#D8E2F0]">{(plan.kpis.green_deviation * 100).toFixed(1)}%</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
