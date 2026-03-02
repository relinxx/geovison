import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Layers, Loader2, Play, AlertCircle, CheckCircle, XCircle } from 'lucide-react';
import { apiClient, API_BASE_URL, toWebSocketBaseUrl } from '../../utils/api';

type LayoutStage =
  | 'roads'
  | 'blocks'
  | 'plots'
  | 'buildings'
  | 'green'
  | 'density'
  | 'networks'
  | 'cached'
  | 'failed';

type LayoutJobStatus = 'idle' | 'queued' | 'running' | 'completed' | 'failed';

interface LayoutSynthesisPanelProps {
  jobId: string | null;
  planId: string | null;
  disabled?: boolean;
  onLayoutLoaded?: (layers: Record<string, any>) => void;
  onLayerVisibilityChange?: (visibility: Record<string, boolean>) => void;
}

const DEFAULT_LAYERS: Array<{ key: string; label: string }> = [
  { key: 'roads', label: 'Roads' },
  { key: 'blocks', label: 'Blocks' },
  { key: 'plots', label: 'Plots' },
  { key: 'buildings', label: 'Buildings' },
  { key: 'green', label: 'Green' },
  { key: 'density', label: 'Density' },
  { key: 'networks', label: 'Networks' },
];

function extractLayoutLayers(res: any): Record<string, any> | null {
  if (!res) return null;

  // Backend returns layers at the top-level: { roads, blocks, plots, ... , metadata }
  const candidateKeys = ['roads', 'blocks', 'plots', 'buildings', 'green', 'density', 'networks'];
  const out: Record<string, any> = {};
  for (const k of candidateKeys) {
    if (res[k]) out[k] = res[k];
  }
  if (Object.keys(out).length > 0) return out;

  // Backward/alternate shapes (if wrapped)
  const wrapped = res.layers || res?.result?.layers;
  if (wrapped && typeof wrapped === 'object') return wrapped;
  return null;
}

export function LayoutSynthesisPanel({
  jobId,
  planId,
  disabled = false,
  onLayoutLoaded,
  onLayerVisibilityChange,
}: LayoutSynthesisPanelProps) {
  const [status, setStatus] = useState<LayoutJobStatus>('idle');
  const [layoutJobId, setLayoutJobId] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ stage: LayoutStage; percent: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [liveUpdatesConnected, setLiveUpdatesConnected] = useState(false);
  const [layers, setLayers] = useState<Record<string, any> | null>(null);

  const [layerVisibility, setLayerVisibility] = useState<Record<string, boolean>>(() => {
    const v: Record<string, boolean> = {};
    for (const l of DEFAULT_LAYERS) v[l.key] = false;
    return v;
  });

  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    onLayerVisibilityChange?.(layerVisibility);
  }, [layerVisibility, onLayerVisibilityChange]);

  const canGenerate = useMemo(() => {
    return !disabled && !!jobId && !!planId && status !== 'queued' && status !== 'running';
  }, [disabled, jobId, planId, status]);

  const closeWs = () => {
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // ignore
      }
      wsRef.current = null;
    }
    setLiveUpdatesConnected(false);
  };

  useEffect(() => {
    closeWs();
    setStatus('idle');
    setLayoutJobId(null);
    setProgress(null);
    setError(null);
    setLayers(null);
  }, [jobId, planId]);

  useEffect(() => {
    if (!layoutJobId) return;
    if (status === 'completed' || status === 'failed' || status === 'idle') return;

    let isActive = true;
    closeWs();

    const wsBase = toWebSocketBaseUrl(API_BASE_URL);
    const wsUrl = `${wsBase}/spatial/layout/ws/${layoutJobId}`;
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

    ws.onerror = () => {
      if (!isActive) return;
      setLiveUpdatesConnected(false);
    };

    ws.onmessage = async (event) => {
      if (!isActive) return;

      try {
        const msg = JSON.parse(event.data);
        const msgType: string = msg?.type;
        const payload = msg?.payload || {};

        if (msgType === 'progress') {
          setStatus('running');
          if (payload.stage && payload.percent !== undefined) {
            setProgress({ stage: payload.stage as LayoutStage, percent: Number(payload.percent) });
          }
        }

        if (msgType === 'completed') {
          setStatus('completed');
          if (payload.stage && payload.percent !== undefined) {
            setProgress({ stage: payload.stage as LayoutStage, percent: Number(payload.percent) });
          }

          if (jobId && planId) {
            try {
              const res: any = await apiClient.getLayout(jobId, planId);
              const layersResp = extractLayoutLayers(res);
              if (layersResp) {
                setLayers(layersResp);
                onLayoutLoaded?.(layersResp);

                setLayerVisibility((prev) => {
                  const next = { ...prev };
                  for (const k of Object.keys(layersResp)) {
                    if (k in next) next[k] = true;
                  }
                  return next;
                });
              }
            } catch (e) {
              // ignore
            }
          }

          closeWs();
        }

        if (msgType === 'failed') {
          setStatus('failed');
          setError(payload.error || 'Layout synthesis failed');
          closeWs();
        }
      } catch {
        // ignore
      }
    };

    return () => {
      isActive = false;
      closeWs();
    };
  }, [layoutJobId, status, jobId, planId, onLayoutLoaded]);

  const handleGenerate = useCallback(async () => {
    if (!jobId || !planId) return;

    setError(null);
    setStatus('queued');
    setProgress({ stage: 'roads', percent: 0 });
    setLayers(null);

    try {
      const resp: any = await apiClient.enqueueLayout(jobId, planId);
      const ljid = String(resp.layout_job_id || '');
      setLayoutJobId(ljid);

      const s = String(resp.status || '').toLowerCase() as LayoutJobStatus;
      if (s === 'completed') {
        setStatus('completed');
        try {
          const res: any = await apiClient.getLayout(jobId, planId);
          const layersResp = extractLayoutLayers(res);
          if (layersResp) {
            setLayers(layersResp);
            onLayoutLoaded?.(layersResp);
          }
        } catch {
          // ignore
        }
      } else {
        setStatus('queued');
      }
    } catch (e: any) {
      setError(e?.message || 'Failed to enqueue layout job');
      setStatus('failed');
    }
  }, [jobId, planId, onLayoutLoaded]);

  const handleToggleLayer = useCallback((key: string) => {
    setLayerVisibility((prev) => ({ ...prev, [key]: !prev[key] }));
  }, []);

  const canDownload = useMemo(() => {
    return !!layers && Object.keys(layers).length > 0;
  }, [layers]);

  const handleDownloadLayer = useCallback(
    (key: string) => {
      if (!layers || !layers[key]) return;
      const blob = new Blob([JSON.stringify(layers[key], null, 2)], { type: 'application/geo+json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${key}.geojson`;
      a.click();
      URL.revokeObjectURL(url);
    },
    [layers]
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <Layers className="w-4 h-4 text-[#4FFFA7]" />
        <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider">Layout Synthesis</h3>
      </div>

      {(status === 'queued' || status === 'running') && (
        <div className="flex items-center justify-between">
          <div className="text-xs text-[#D8E2F0]/70">Live updates</div>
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

      <div className="rounded-xl bg-[#0F1F3D] border border-[#1a2f4d] p-4 space-y-3">
        <div className="space-y-1">
          <label className="text-xs text-[#D8E2F0]/70">Job ID</label>
          <input
            value={jobId ?? ''}
            readOnly
            className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]/70"
          />
        </div>

        <div className="space-y-1">
          <label className="text-xs text-[#D8E2F0]/70">Plan ID</label>
          <input
            value={planId ?? ''}
            readOnly
            className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]/70"
          />
        </div>

        {error && (
          <div className="flex items-center gap-2 text-xs text-red-300 bg-red-900/20 p-3 rounded-lg">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            {error}
          </div>
        )}

        {(status === 'queued' || status === 'running') && progress && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#D8E2F0]/70">{progress.stage}</span>
              <span className="text-[#4FFFA7]">{Math.max(0, Math.min(100, progress.percent))}%</span>
            </div>
            <div className="h-2 bg-[#1a2f4d] rounded-full overflow-hidden">
              <div
                className="h-full bg-[#4FFFA7] transition-all duration-300"
                style={{ width: `${Math.max(0, Math.min(100, progress.percent))}%` }}
              />
            </div>
          </div>
        )}

        {status === 'completed' && (
          <div className="flex items-center gap-2 text-xs text-[#4FFFA7]">
            <CheckCircle className="w-4 h-4" />
            Completed
          </div>
        )}

        {status === 'failed' && (
          <div className="flex items-center gap-2 text-xs text-red-300">
            <XCircle className="w-4 h-4" />
            Failed
          </div>
        )}

        <button
          type="button"
          onClick={handleGenerate}
          disabled={!canGenerate}
          className={`w-full flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${
            canGenerate
              ? 'bg-[#4FFFA7] text-[#0B1E39] hover:bg-[#4FFFA7]/90'
              : 'bg-[#1a2f4d] text-[#D8E2F0]/50 cursor-not-allowed'
          }`}
        >
          {status === 'running' || status === 'queued' ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Running...
            </>
          ) : (
            <>
              <Play className="w-4 h-4" />
              Generate Layout
            </>
          )}
        </button>

        <div className="pt-3 border-t border-[#1a2f4d] space-y-2">
          <div className="text-xs font-semibold text-[#4FFFA7]">Layers</div>
          <div className="space-y-2">
            {DEFAULT_LAYERS.map((l) => {
              const has = !!layers && !!layers[l.key];
              const checked = !!layerVisibility[l.key];
              return (
                <div key={l.key} className="flex items-center justify-between">
                  <label className="flex items-center gap-2 text-xs text-[#D8E2F0]/70">
                    <input
                      type="checkbox"
                      className="accent-[#4FFFA7]"
                      checked={checked}
                      onChange={() => handleToggleLayer(l.key)}
                      disabled={!has}
                    />
                    {l.label}
                  </label>
                  <button
                    type="button"
                    className={`text-xs transition-colors ${
                      canDownload && has ? 'text-[#4FFFA7] hover:text-[#4FFFA7]/80' : 'text-[#D8E2F0]/30'
                    }`}
                    onClick={() => handleDownloadLayer(l.key)}
                    disabled={!canDownload || !has}
                  >
                    Download
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
