import { MapContainer, TileLayer, GeoJSON } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { useEffect, useState } from 'react';
import type { ParcelSuitabilityScores } from '../../types';

interface ParcelMapProps {
  geoJsonUrl: string;
  scoresById: Map<string, ParcelSuitabilityScores>;
  colorMode: 'environmental_risk' | 'residential' | 'commercial' | 'industrial' | 'green' | 'best' | 'dominant';
  onParcelSelect?: (apn: string, properties: FeatureProperties) => void;
}

interface FeatureProperties {
  APN: string;
  xgb_risk_score?: number;
  rule_risk_score?: number;
  [key: string]: any;
}

export function ParcelMap({ geoJsonUrl, scoresById, colorMode, onParcelSelect }: ParcelMapProps) {
  const [data, setData] = useState<any | null>(null);

  useEffect(() => {
    fetch(geoJsonUrl)
      .then((res) => res.json())
      .then((json) => setData(json))
      .catch((err) => {
        console.error('Failed to load parcels GeoJSON:', err);
      });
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

  if (!data) return null;

  // Rough center on San Diego; adjust zoom as needed
  const center: [number, number] = [32.8, -117.0];

  return (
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
      <GeoJSON
        data={data}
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
  );
}
