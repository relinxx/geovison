import { MapContainer, TileLayer, GeoJSON, useMap } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { useEffect, useState, useMemo, useCallback, useRef } from 'react';
import type { ParcelSuitabilityScores } from '../../types';
import { Loader2 } from 'lucide-react';

interface ParcelMapProps {
  geoJsonUrl: string;
  scoresById: Map<string, ParcelSuitabilityScores>;
  colorMode: 'environmental_risk' | 'residential' | 'commercial' | 'industrial' | 'green' | 'best' | 'dominant';
  onParcelSelect?: (apn: string, properties: FeatureProperties) => void;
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
  /** Show spatial operations overlay */
  showSpatialOverlay?: boolean;
  /** Spatial operations overlay data (GeoJSON FeatureCollection) */
  spatialOverlayData?: any;
  /** Layout synthesis overlay layers keyed by layer name */
  layoutOverlayLayers?: Record<string, any> | null;
  /** Layout layer visibility map keyed by layer name */
  layoutLayerVisibility?: Record<string, boolean> | null;
  /** Callback when total parcels count is determined */
  onTotalParcelsCount?: (count: number) => void;
}

interface FeatureProperties {
  APN: string;
  xgb_risk_score?: number;
  rule_risk_score?: number;
  [key: string]: any;
}

function MapBoundsTracker({ onBoundsChange }: { onBoundsChange: (bounds: any) => void }) {
  const map = useMap();
  const lastKeyRef = useRef<string>('');

  useEffect(() => {
    const updateBounds = () => {
      const b = map.getBounds();
      const key = `${b.getWest().toFixed(6)},${b.getSouth().toFixed(6)},${b.getEast().toFixed(6)},${b.getNorth().toFixed(6)}`;
      if (key === lastKeyRef.current) return;
      lastKeyRef.current = key;
      onBoundsChange(b);
    };

    map.on('moveend', updateBounds);
    map.on('zoomend', updateBounds);
    updateBounds();

    return () => {
      map.off('moveend', updateBounds);
      map.off('zoomend', updateBounds);
    };
  }, [map, onBoundsChange]);

  return null;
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

export function ParcelMap({ 
  geoJsonUrl, 
  scoresById, 
  colorMode, 
  onParcelSelect, 
  onlyWithZoning = false, 
  zoningProperty = 'ZONING_CODE', 
  zoningExcludeValues = ['', 'UNKNOWN', null, undefined],
  showPlanOverlays = false,
  planOverlayData,
  showSpatialOverlay = false,
  spatialOverlayData,
  layoutOverlayLayers = null,
  layoutLayerVisibility = null,
  onTotalParcelsCount
}: ParcelMapProps) {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [mapBounds, setMapBounds] = useState<any>(null);
  const previousDataRef = useRef<any>(null);

  // Lazy load GeoJSON data
  useEffect(() => {
    setLoading(true);
    fetch(geoJsonUrl)
      .then((res) => res.json())
      .then((json) => {
        setData(json);
        // Notify parent of total count
        if (onTotalParcelsCount && json?.features) {
          onTotalParcelsCount(json.features.length);
        }
        setLoading(false);
      })
      .catch((err) => {
        console.error('Failed to load parcels GeoJSON:', err);
        setLoading(false);
      });
  }, [geoJsonUrl, onTotalParcelsCount]);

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
    const apn = String(props.APN ?? '');
    const scores = scoresById.get(apn);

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
        color: '#111827',
        weight: 1,
        fillOpacity: 0.8,
        fillColor,
      };
    }

    // Fallback: neutral styling if not using env risk mode yet
    return {
      color: '#4b5563',
      weight: 1,
      fillOpacity: 0.3,
      fillColor: '#1f2937',
    };
  }, [scoresById, colorMode]);

  const handleEachFeature = useCallback((feature: any, layer: any) => {
    const props: FeatureProperties = (feature.properties || {}) as FeatureProperties;
    const apn = String(props.APN ?? '');
    if (!apn) return;
    layer.on('click', () => {
      if (onParcelSelect) {
        onParcelSelect(apn, props);
      }
    });
  }, [onParcelSelect]);

  const handleBoundsChange = useCallback((b: any) => {
    setMapBounds(b);
  }, []);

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
        <MapBoundsTracker onBoundsChange={handleBoundsChange} />
        {processedData && (
          <GeoJSON
            key={`parcels-${processedData.features?.length || 0}`}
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
        {showSpatialOverlay && spatialOverlayData && (
          <GeoJSON
            data={spatialOverlayData}
            style={{
              color: '#f97316',
              weight: 2,
              fillOpacity: 0.12,
              fillColor: '#f97316',
            }}
          />
        )}

        {layoutOverlayLayers && (
          <>
            {Object.entries(layoutOverlayLayers).map(([key, layerData]) => {
              const visible = layoutLayerVisibility ? !!layoutLayerVisibility[key] : true;
              if (!visible) return null;
              if (!layerData) return null;

              const isLine = key === 'roads' || key === 'networks';
              const isDensity = key === 'density';
              const color =
                key === 'roads'
                  ? '#60a5fa'
                  : key === 'networks'
                    ? '#a78bfa'
                    : key === 'density'
                      ? '#facc15'
                      : '#34d399';

              const densityStyle = (feature: any) => {
                const props = (feature && feature.properties) || {};
                const raw = Number(props.intensity);
                const t = Number.isFinite(raw) ? Math.max(0, Math.min(1, raw)) : 0;

                // Simple sequential ramp: light yellow -> orange -> red
                // t=0   -> #fef9c3
                // t=0.5 -> #fdba74
                // t=1   -> #ef4444
                const lerp = (a: number, b: number, x: number) => Math.round(a + (b - a) * x);

                const c0 = { r: 254, g: 249, b: 195 }; // #fef9c3
                const c1 = { r: 253, g: 186, b: 116 }; // #fdba74
                const c2 = { r: 239, g: 68, b: 68 }; // #ef4444

                const mid = t <= 0.5;
                const x = mid ? t / 0.5 : (t - 0.5) / 0.5;
                const from = mid ? c0 : c1;
                const to = mid ? c1 : c2;

                const r = lerp(from.r, to.r, x);
                const g = lerp(from.g, to.g, x);
                const b = lerp(from.b, to.b, x);
                const fillColor = `rgb(${r},${g},${b})`;

                return {
                  color: '#0b1220',
                  weight: 1,
                  fillOpacity: 0.55,
                  fillColor,
                };
              };

              return (
                <GeoJSON
                  key={`layout-${key}`}
                  data={layerData as any}
                  style={
                    isDensity
                      ? (densityStyle as any)
                      : ({
                          color,
                          weight: isLine ? 3 : 2,
                          fillOpacity: isLine ? 0 : 0.12,
                          fillColor: color,
                        } as any)
                  }
                />
              );
            })}
          </>
        )}
      </MapContainer>
    </div>
  );
}
