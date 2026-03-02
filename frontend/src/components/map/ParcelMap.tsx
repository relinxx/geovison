import { MapContainer, TileLayer, GeoJSON, useMap } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import * as L from 'leaflet';
import { useEffect, useState, useMemo, useCallback, useRef } from 'react';
import type { LandUseAssignment, ParcelSuitabilityScores } from '../../types';
import { Loader2 } from 'lucide-react';

interface ParcelMapProps {
  geoJsonUrl: string;
  scoresById: Map<string, ParcelSuitabilityScores>;
  colorMode:
    | 'environmental_risk'
    | 'residential'
    | 'commercial'
    | 'industrial'
    | 'green'
    | 'best'
    | 'dominant'
    | 'land_use_plan';
  onParcelSelect?: (apn: string, properties: FeatureProperties, feature: any) => void;
  onFeaturesLoaded?: (features: any[]) => void;
  /** When true, only render features with a valid zoning property (default key 'ZONING_CODE'). */
  onlyWithZoning?: boolean;
  /** Property name to check for zoning existence; defaults to 'ZONING_CODE'. */
  zoningProperty?: string;
  /** Values to exclude for zoningProperty (e.g., '', 'UNKNOWN', null). */
  zoningExcludeValues?: Array<string | null | undefined>;
  /** Show plan overlays */
  showPlanOverlays?: boolean;
  /** Plan overlay data (GeoJSON) */
  planOverlayData?: any;
  /** Callback when total parcels count is determined */
  onTotalParcelsCount?: (count: number) => void;
  /** Currently selected parcel IDs/APNs for highlight styling. */
  selectedParcelIds?: string[];
  /** Optional plan assignments used by `land_use_plan` mode. */
  landUsePlanByParcel?: Map<string, LandUseAssignment>;
  /** Fit map viewport to loaded GeoJSON bounds after load. */
  autoFitToData?: boolean;
}

interface FeatureProperties {
  APN?: string;
  xgb_risk_score?: number;
  rule_risk_score?: number;
  [key: string]: any;
}

const PARCEL_ID_KEYS = [
  'APN',
  'apn',
  'parcel_id',
  'parcelId',
  'PARCELID',
  'PARNO',
  'id',
  'OBJECTID',
] as const;

function getParcelId(feature: any): string {
  const props = (feature?.properties || {}) as Record<string, unknown>;
  for (const key of PARCEL_ID_KEYS) {
    const value = props[key];
    if (value !== null && value !== undefined) {
      const id = String(value).trim();
      if (id) return id;
    }
  }

  const fallback = feature?.id;
  if (fallback !== null && fallback !== undefined) {
    const id = String(fallback).trim();
    if (id) return id;
  }

  return '';
}

function buildFallbackGeoJson(rowCount = 5, colCount = 5) {
  const centerLat = 32.8;
  const centerLon = -117.0;
  const cellSize = 0.01;
  const lon0 = centerLon - (colCount * cellSize) / 2;
  const lat0 = centerLat - (rowCount * cellSize) / 2;

  const features = [];
  let index = 1;
  for (let r = 0; r < rowCount; r += 1) {
    for (let c = 0; c < colCount; c += 1) {
      const minLon = lon0 + c * cellSize;
      const minLat = lat0 + r * cellSize;
      const maxLon = minLon + cellSize;
      const maxLat = minLat + cellSize;
      const risk = (index * 7) % 50;

      features.push({
        type: 'Feature',
        properties: {
          APN: `DEMO-${String(index).padStart(4, '0')}`,
          xgb_risk_score: risk,
          rule_risk_score: risk,
          source: 'fallback-demo',
        },
        geometry: {
          type: 'Polygon',
          coordinates: [[
            [minLon, minLat],
            [maxLon, minLat],
            [maxLon, maxLat],
            [minLon, maxLat],
            [minLon, minLat],
          ]],
        },
      });
      index += 1;
    }
  }

  return {
    type: 'FeatureCollection',
    features,
  };
}

// Component to handle viewport-based lazy loading
function LazyGeoJSONLayer({ 
  data, 
  styleFeature, 
  onEachFeature,
  mapBounds 
}: { 
  data: any; 
  styleFeature: any; 
  onEachFeature: any;
  mapBounds: any;
}) {
  const map = useMap();
  const [visibleFeatures, setVisibleFeatures] = useState<any[]>([]);
  
  useEffect(() => {
    if (!data?.features) return;
    
    // Filter features within current viewport bounds
    const bounds = map.getBounds();
    const filtered = data.features.filter((feature: any) => {
      if (!feature.geometry?.coordinates) return false;
      // Simple bbox check for performance
      const coords = feature.geometry.coordinates[0];
      if (!coords || coords.length === 0) return false;
      
      // Check if any coordinate is within bounds
      return coords.some((coord: [number, number]) => {
        return bounds.contains([coord[1], coord[0]]);
      });
    });
    
    setVisibleFeatures(filtered);
  }, [data, map, mapBounds]);
  
  const visibleData = useMemo(() => ({
    ...data,
    features: visibleFeatures
  }), [data, visibleFeatures]);
  
  if (visibleFeatures.length === 0) return null;
  
  return (
    <GeoJSON
      data={visibleData}
      style={styleFeature}
      onEachFeature={onEachFeature}
    />
  );
}

function FitToGeoJsonBounds({
  data,
  enabled,
}: {
  data: any;
  enabled: boolean;
}) {
  const map = useMap();

  useEffect(() => {
    if (!enabled || !data?.features || !Array.isArray(data.features) || data.features.length === 0) {
      return;
    }

    const layer = L.geoJSON(data);
    const bounds = layer.getBounds();
    if (!bounds.isValid()) {
      return;
    }

    map.invalidateSize();
    map.fitBounds(bounds, {
      padding: [24, 24],
      maxZoom: 16,
    });
  }, [data, enabled, map]);

  return null;
}
	
export function ParcelMap({ 
  geoJsonUrl, 
  scoresById, 
  colorMode, 
  onParcelSelect, 
  onFeaturesLoaded,
  onlyWithZoning = false, 
  zoningProperty = 'ZONING_CODE', 
  zoningExcludeValues = ['', 'UNKNOWN', null, undefined],
  showPlanOverlays = false,
  planOverlayData,
  onTotalParcelsCount,
  selectedParcelIds = [],
  landUsePlanByParcel,
  autoFitToData = false,
}: ParcelMapProps) {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [usingFallbackData, setUsingFallbackData] = useState(false);
  const [mapBounds, setMapBounds] = useState<any>(null);
  const previousDataRef = useRef<any>(null);
  const selectedIdSet = useMemo(() => new Set(selectedParcelIds), [selectedParcelIds]);

  // Lazy load GeoJSON data
  useEffect(() => {
    setLoading(true);
    setLoadError(null);
    setUsingFallbackData(false);
    fetch(geoJsonUrl)
      .then((res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status} while loading ${geoJsonUrl}`);
        }
        return res.json();
      })
      .then((json) => {
        if (!json?.features || !Array.isArray(json.features) || json.features.length === 0) {
          throw new Error(`No parcel features found in ${geoJsonUrl}`);
        }
        setData(json);
        if (onFeaturesLoaded) {
          onFeaturesLoaded(Array.isArray(json.features) ? json.features : []);
        }
        // Notify parent of total count
        if (onTotalParcelsCount && json?.features) {
          onTotalParcelsCount(json.features.length);
        }
        setLoading(false);
      })
      .catch((err) => {
        const message = err instanceof Error ? err.message : String(err);
        console.error('Failed to load parcels GeoJSON:', err);
        setLoadError(message);
        const fallback = buildFallbackGeoJson();
        setData(fallback);
        setUsingFallbackData(true);
        if (onFeaturesLoaded) {
          onFeaturesLoaded(fallback.features);
        }
        if (onTotalParcelsCount) {
          onTotalParcelsCount(fallback.features.length);
        }
        setLoading(false);
      });
  }, [geoJsonUrl, onFeaturesLoaded, onTotalParcelsCount]);

  // Efficient GeoJSON diff - only update when data actually changes
  const processedData = useMemo(() => {
    if (!data) return null;
    
    // Check if data has actually changed
    if (previousDataRef.current === data) {
      return previousDataRef.current;
    }
    
    // Optionally filter features to only those with zoning info
    let renderData = data;
    if (onlyWithZoning && data && Array.isArray(data.features)) {
      const excludeSet = new Set(
        zoningExcludeValues.map((v) => (typeof v === 'string' ? v.toUpperCase().trim() : v))
      );
      const filtered = data.features.filter((f: any) => {
        const props = (f && f.properties) || {};
        const val = props[zoningProperty];
        if (val === null || val === undefined) return false;
        if (typeof val === 'string') {
          const norm = val.toUpperCase().trim();
          return !excludeSet.has(norm) && norm.length > 0;
        }
        return true;
      });
      renderData = { ...data, features: filtered };
    }
    
    previousDataRef.current = renderData;
    return renderData;
  }, [data, onlyWithZoning, zoningProperty, zoningExcludeValues]);

  const styleFeature = useCallback((feature: any) => {
    const props: FeatureProperties = feature.properties || {};
    const apn = getParcelId(feature);
    const scores = scoresById.get(apn);
    const isSelected = selectedIdSet.has(apn);

    if (colorMode === 'land_use_plan') {
      const assignment = landUsePlanByParcel?.get(apn);
      const landUseColors: Record<LandUseAssignment, string> = {
        residential: '#3BC7F5',
        commercial: '#FFB86C',
        industrial: '#ef4444',
        green: '#4FFFA7',
      };
      const hasAssignment = Boolean(assignment);
      const fillColor = hasAssignment ? landUseColors[assignment!] : '#475569';

      return {
        color: isSelected ? '#f8fafc' : '#94a3b8',
        weight: isSelected ? 3 : 1.2,
        fillOpacity: hasAssignment ? 0.85 : 0.45,
        fillColor,
      };
    }

    let score = 0;
    if (colorMode === 'environmental_risk') {
      if (scores?.environmental_risk !== undefined) {
        score = scores.environmental_risk;
      } else if (props.xgb_risk_score !== undefined) {
        score = (props.xgb_risk_score as number) / 100;
      } else if (props.rule_risk_score !== undefined) {
        score = (props.rule_risk_score as number) / 100;
      }

      // Clamp risk to [0,1]
      const r = Math.max(0, Math.min(1, score));

      // Discrete 5-band colors tuned for 0-100 risk scores:
      // 0-10 very low, 10-20 low, 20-30 medium-low, 30-40 medium-high, >40 high.
      let fillColor: string;
      if (r <= 0.10) {
        fillColor = '#166534'; // very low - dark green
      } else if (r <= 0.20) {
        fillColor = '#4ade80'; // low - light green
      } else if (r <= 0.30) {
        fillColor = '#eab308'; // medium-low - yellow
      } else if (r <= 0.40) {
        fillColor = '#f97316'; // medium-high - orange
      } else {
        fillColor = '#ef4444'; // high - red
      }

      return {
        color: isSelected ? '#3BC7F5' : '#111827',
        weight: isSelected ? 3 : 1,
        fillOpacity: isSelected ? 0.95 : 0.8,
        fillColor,
      };
    }

    // Fallback: neutral styling if not using env risk mode yet
    return {
      color: isSelected ? '#3BC7F5' : '#4b5563',
      weight: isSelected ? 3 : 1,
      fillOpacity: isSelected ? 0.7 : 0.3,
      fillColor: '#1f2937',
    };
  }, [scoresById, colorMode, selectedIdSet, landUsePlanByParcel]);

  const handleEachFeature = useCallback((feature: any, layer: any) => {
    const props: FeatureProperties = (feature.properties || {}) as FeatureProperties;
    const apn = getParcelId(feature);
    if (!apn) return;
    layer.on('mouseover', () => {
      layer.setStyle({ weight: 2, color: '#4FFFA7' });
    });
    layer.on('mouseout', () => {
      layer.setStyle(styleFeature(feature));
    });
    layer.on('click', () => {
      if (onParcelSelect) {
        onParcelSelect(apn, props, feature);
      }
    });
  }, [onParcelSelect, styleFeature]);

  // Update bounds when map moves for lazy loading
  const MapBoundsTracker = () => {
    const map = useMap();
    
    useEffect(() => {
      const updateBounds = () => {
        setMapBounds(map.getBounds());
      };

      const invalidateSize = () => {
        map.invalidateSize();
      };
      
      map.on('moveend', updateBounds);
      map.on('zoomend', updateBounds);
      window.addEventListener('resize', invalidateSize);
      const resizeTimer = window.setTimeout(invalidateSize, 0);
      updateBounds();
      
      return () => {
        map.off('moveend', updateBounds);
        map.off('zoomend', updateBounds);
        window.removeEventListener('resize', invalidateSize);
        window.clearTimeout(resizeTimer);
      };
    }, [map]);
    
    return null;
  };

  // Rough center on San Diego; adjust zoom as needed
  const center: [number, number] = [32.8, -117.0];

  return (
    <div className="relative w-full h-full">
      {loading && (
        <div className="absolute inset-0 bg-[#0B1E39]/80 flex items-center justify-center z-[1000]">
          <div className="flex flex-col items-center gap-3">
            <Loader2 className="w-8 h-8 text-[#4FFFA7] animate-spin" />
            <span className="text-sm text-[#D8E2F0]">Loading parcels...</span>
          </div>
        </div>
      )}
      {loadError && (
        <div className="absolute top-3 left-3 right-3 z-[1001] rounded-md border border-[#f97316]/50 bg-[#7c2d12]/70 px-3 py-2 text-xs text-[#FED7AA]">
          Failed to load parcel GeoJSON. Using demo fallback parcels. Details: {loadError}
        </div>
      )}
      {usingFallbackData && (
        <div className="absolute bottom-3 right-3 z-[1001] rounded-md border border-[#3BC7F5]/50 bg-[#0B1E39]/80 px-2 py-1 text-[11px] text-[#3BC7F5]">
          Demo parcel data
        </div>
      )}
      <MapContainer
        center={center}
        zoom={10}
        style={{ width: '100%', height: '100%' }}
        scrollWheelZoom={true}
      >
        <TileLayer
          attribution='&copy; OpenStreetMap contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <MapBoundsTracker />
        <FitToGeoJsonBounds data={processedData} enabled={autoFitToData} />
        {processedData && (
          <GeoJSON
            key={`parcels-${processedData.features?.length || 0}-${selectedParcelIds.join('|')}`}
            data={processedData}
            style={styleFeature as any}
            onEachFeature={handleEachFeature}
          />
        )}
        {showPlanOverlays && planOverlayData && (
          <GeoJSON
            data={planOverlayData}
            style={{
              color: '#4FFFA7',
              weight: 2,
              fillOpacity: 0.1,
              fillColor: '#4FFFA7',
            }}
          />
        )}
      </MapContainer>
    </div>
  );
}
