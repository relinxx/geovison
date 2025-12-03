import React, { useEffect, useState } from 'react';
import { MapContainer, TileLayer, GeoJSON } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import type { ParcelSuitabilityScores } from '../../types';
import L from 'leaflet';

// API base URL for backend fallback
const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000';

// Fix for Leaflet default icon issue with bundlers (Vite/Webpack)
// This is a common problem where the icon paths don't resolve correctly
// Delete the default icon and use CDN URLs
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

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
}

interface FeatureProperties {
  APN: string;
  xgb_risk_score?: number;
  rule_risk_score?: number;
  [key: string]: any;
}

export function ParcelMap({ geoJsonUrl, scoresById, colorMode, onParcelSelect, onlyWithZoning = false, zoningProperty = 'ZONING_CODE', zoningExcludeValues = ['', 'UNKNOWN', null, undefined] }: ParcelMapProps) {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    
    // Determine backend API endpoint based on the requested file
    const getBackendEndpoint = (url: string): string | null => {
      if (url.includes('parcels_env_risk_clipped')) {
        return `${API_BASE_URL}/geojson/parcels_env_risk_clipped`;
      } else if (url.includes('parcels_unified')) {
        return `${API_BASE_URL}/geojson/parcels_unified`;
      }
      return null;
    };

    const backendEndpoint = getBackendEndpoint(geoJsonUrl);
    
    // Try static file first, then fallback to backend API
    const tryLoad = async () => {
      try {
        // First attempt: try static file
        const response = await fetch(geoJsonUrl);
        if (response.ok) {
          const json = await response.json();
          setData(json);
          setLoading(false);
          return;
        }
        throw new Error(`Static file not found: ${response.status}`);
      } catch (staticError) {
        console.warn('Static file load failed, trying backend API:', staticError);
        
        // Fallback: try backend API
        if (backendEndpoint) {
          try {
            const apiResponse = await fetch(backendEndpoint);
            if (apiResponse.ok) {
              const json = await apiResponse.json();
              setData(json);
              setLoading(false);
              return;
            }
            throw new Error(`Backend API failed: ${apiResponse.status}`);
          } catch (apiError) {
            console.error('Backend API also failed:', apiError);
            setError(
              `Failed to load map data. Tried:\n` +
              `1. Static file: ${geoJsonUrl}\n` +
              `2. Backend API: ${backendEndpoint}\n\n` +
              `Please ensure the backend is running or place the GeoJSON file in the public folder.`
            );
            setLoading(false);
          }
        } else {
          setError(`Failed to load GeoJSON from ${geoJsonUrl}. No backend fallback available.`);
          setLoading(false);
        }
      }
    };

    tryLoad();
  }, [geoJsonUrl]);

  const styleFeature = (feature: any) => {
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
  };

  // Show loading state
  if (loading) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#0B1E39]">
        <div className="text-center">
          <div className="animate-pulse text-[#4FFFA7] mb-2">Loading map...</div>
          <div className="text-sm text-[#D8E2F0]/60">Fetching GeoJSON data</div>
        </div>
      </div>
    );
  }

  // Show error state
  if (error || !data) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#0B1E39]">
        <div className="text-center p-4">
          <div className="text-red-400 mb-2">⚠️ Map Error</div>
          <div className="text-sm text-[#D8E2F0]/80 mb-2">
            {error || 'Failed to load map data'}
          </div>
          <div className="text-xs text-[#D8E2F0]/60">
            URL: {geoJsonUrl}
          </div>
        </div>
      </div>
    );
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
      return true; // non-string, present values count as valid
    });
    renderData = { ...data, features: filtered };
  }

  // Rough center on San Diego; adjust zoom as needed
  const center: [number, number] = [32.8, -117.0];

  return (
    <div className="w-full h-full" style={{ minHeight: '400px' }}>
      <MapContainer
        center={center}
        zoom={10}
        style={{ width: '100%', height: '100%', minHeight: '400px' }}
        scrollWheelZoom={true}
        className="z-0"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <GeoJSON
          data={renderData}
          style={styleFeature as any}
          onEachFeature={(feature, layer) => {
            const props: FeatureProperties = (feature.properties || {}) as FeatureProperties;
            const apn = String(props.APN ?? '');
            if (!apn) return;
            layer.on('click', () => {
              if (onParcelSelect) {
                onParcelSelect(apn, props);
              }
            });
          }}
        />
      </MapContainer>
    </div>
  );
}
