import { useMemo, useState } from 'react';
import { Wand2, XCircle } from 'lucide-react';
import { apiClient } from '../../utils/api';
import type { SpatialGenerationType, SpatialGenerateResponse } from '../../types';

type GeoJSONFeature = {
  type: 'Feature';
  geometry: any;
  properties?: Record<string, any>;
};

type GeoJSONFeatureCollection = {
  type: 'FeatureCollection';
  features: GeoJSONFeature[];
};

interface SpatialOperationsPanelProps {
  allParcelsData: GeoJSONFeatureCollection | null;
  selectedParcelIds: string[];
  onResult: (result: SpatialGenerateResponse) => void;
  onClear: () => void;
  disabled?: boolean;
}

export function SpatialOperationsPanel({
  allParcelsData,
  selectedParcelIds,
  onResult,
  onClear,
  disabled = false,
}: SpatialOperationsPanelProps) {
  const [operation, setOperation] = useState<SpatialGenerationType>('parcel_subdivision');
  const [targetArea, setTargetArea] = useState<number>(1000);
  const [minArea, setMinArea] = useState<number>(100);
  const [bufferDistance, setBufferDistance] = useState<number>(50);
  const [gridCellSize, setGridCellSize] = useState<number>(500);
  const [mergeBy, setMergeBy] = useState<'adjacency' | 'attribute' | 'threshold'>('adjacency');
  const [splitCoords, setSplitCoords] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedFeatures = useMemo(() => {
    if (!allParcelsData?.features?.length) return [];
    if (!selectedParcelIds.length) return [];

    const selectedSet = new Set(selectedParcelIds.map((x) => String(x)));
    return allParcelsData.features.filter((f: any) => {
      const apn = String((f?.properties && (f.properties.APN ?? f.properties.apn ?? f.properties.id)) ?? '');
      return selectedSet.has(apn);
    });
  }, [allParcelsData, selectedParcelIds]);

  const canRun = !disabled && selectedFeatures.length > 0 && !loading;

  const parseSplitCoords = (value: string) => {
    const trimmed = value.trim();
    if (!trimmed) return null;

    const parts = trimmed
      .split(';')
      .map((p) => p.trim())
      .filter(Boolean);

    const coords: number[][] = [];
    for (const p of parts) {
      const [lngStr, latStr] = p.split(',').map((x) => x.trim());
      const lng = Number(lngStr);
      const lat = Number(latStr);
      if (!Number.isFinite(lng) || !Number.isFinite(lat)) return null;
      coords.push([lng, lat]);
    }

    if (coords.length < 2) return null;
    return coords;
  };

  const runOperation = async () => {
    setError(null);

    if (!allParcelsData) {
      setError('Parcels are still loading.');
      return;
    }

    if (!selectedFeatures.length) {
      setError('Select one or more parcels first.');
      return;
    }

    setLoading(true);
    try {
      const parcels = selectedFeatures as any;

      const parameters: Record<string, any> = {};
      if (operation === 'parcel_subdivision') {
        parameters.target_area = targetArea;
        parameters.min_area = minArea;
      }
      if (operation === 'buffer_zones') {
        parameters.distance = bufferDistance;
      }
      if (operation === 'grid') {
        parameters.cell_size = gridCellSize;
      }
      if (operation === 'merge_parcels') {
        parameters.merge_by = mergeBy;
      }
      if (operation === 'split_parcels') {
        const coords = parseSplitCoords(splitCoords);
        if (!coords) {
          setError('Split line coordinates must be: lng,lat; lng,lat; ... (at least 2 points).');
          return;
        }
        parameters.split_by = 'line';
        parameters.split_geometry = { type: 'LineString', coordinates: coords };
      }

      const result = await apiClient.generateSpatial({
        parcels,
        generation_type: operation,
        parameters,
      } as any);

      onResult(result);
    } catch (e: any) {
      setError(e?.message || 'Failed to run spatial operation');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold text-[#4FFFA7] uppercase tracking-wider flex items-center gap-2">
          <Wand2 className="w-4 h-4" />
          Spatial Operations
        </h3>
        <button
          type="button"
          className="text-[#D8E2F0]/50 hover:text-[#D8E2F0]/80 transition-colors"
          onClick={onClear}
          disabled={disabled}
          title="Clear overlay"
        >
          <XCircle className="w-4 h-4" />
        </button>
      </div>

      <div className="rounded-xl bg-[#0F1F3D] border border-[#1a2f4d] p-4 space-y-3">
        <div className="space-y-2">
          <label className="text-xs text-[#D8E2F0]/70">Operation</label>
          <select
            className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
            value={operation}
            onChange={(e) => setOperation(e.target.value as SpatialGenerationType)}
            disabled={disabled}
          >
            <option value="parcel_subdivision">Subdivision</option>
            <option value="buffer_zones">Buffer Zones</option>
            <option value="voronoi">Voronoi</option>
            <option value="grid">Grid</option>
            <option value="merge_parcels">Merge Parcels</option>
            <option value="split_parcels">Split Parcels</option>
          </select>
        </div>

        {operation === 'parcel_subdivision' && (
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <label className="text-xs text-[#D8E2F0]/70">Target Area</label>
              <input
                type="number"
                className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
                value={targetArea}
                onChange={(e) => setTargetArea(Number(e.target.value))}
                disabled={disabled}
              />
            </div>
            <div className="space-y-2">
              <label className="text-xs text-[#D8E2F0]/70">Min Area</label>
              <input
                type="number"
                className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
                value={minArea}
                onChange={(e) => setMinArea(Number(e.target.value))}
                disabled={disabled}
              />
            </div>
          </div>
        )}

        {operation === 'buffer_zones' && (
          <div className="space-y-2">
            <label className="text-xs text-[#D8E2F0]/70">Distance (meters)</label>
            <input
              type="number"
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
              value={bufferDistance}
              onChange={(e) => setBufferDistance(Number(e.target.value))}
              disabled={disabled}
            />
          </div>
        )}

        {operation === 'grid' && (
          <div className="space-y-2">
            <label className="text-xs text-[#D8E2F0]/70">Cell Size (meters)</label>
            <input
              type="number"
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
              value={gridCellSize}
              onChange={(e) => setGridCellSize(Number(e.target.value))}
              disabled={disabled}
            />
          </div>
        )}

        {operation === 'merge_parcels' && (
          <div className="space-y-2">
            <label className="text-xs text-[#D8E2F0]/70">Merge Strategy</label>
            <select
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0]"
              value={mergeBy}
              onChange={(e) => setMergeBy(e.target.value as any)}
              disabled={disabled}
            >
              <option value="adjacency">Adjacency</option>
              <option value="attribute">Attribute</option>
              <option value="threshold">Threshold</option>
            </select>
          </div>
        )}

        {operation === 'split_parcels' && (
          <div className="space-y-2">
            <label className="text-xs text-[#D8E2F0]/70">Split Line (lng,lat; lng,lat; ...)</label>
            <textarea
              className="w-full bg-[#0B1E39] border border-[#1a2f4d] rounded-lg px-3 py-2 text-sm text-[#D8E2F0] min-h-[70px]"
              value={splitCoords}
              onChange={(e) => setSplitCoords(e.target.value)}
              disabled={disabled}
            />
          </div>
        )}

        {error && <div className="text-xs text-red-300">{error}</div>}

        <button
          type="button"
          className={`w-full rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
            canRun ? 'bg-[#4FFFA7] text-[#0B1E39] hover:bg-[#4FFFA7]/90' : 'bg-[#1a2f4d] text-[#D8E2F0]/50'
          }`}
          onClick={runOperation}
          disabled={!canRun}
        >
          {loading ? 'Running...' : `Run (${selectedFeatures.length})`}
        </button>
      </div>
    </div>
  );
}
