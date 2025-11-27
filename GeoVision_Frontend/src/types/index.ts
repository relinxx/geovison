// Type definitions for the application

export type ZoneType = 'residential' | 'commercial' | 'industrial' | 'mixed' | 'green';
export type MapStyle = 'satellite' | 'street' | 'landuse';
export type SimulationSpeed = 'slow' | 'medium' | 'fast';
export type ViewType = 'home' | 'layers' | 'agents' | 'constraints' | 'settings';

export interface LandUseZone {
  id: string;
  type: ZoneType;
  x: number;
  y: number;
  width: number;
  height: number;
  population?: number;
  compliance: number;
  selected?: boolean;
}

export interface Metrics {
  population: number;
  traffic: number;
  zoning: number;
  environmental: number;
  greenArea: number;
}

export interface GeoJSONExport {
  type: 'FeatureCollection';
  features: Array<{
    type: 'Feature';
    geometry: {
      type: 'Polygon';
      coordinates: number[][][];
    };
    properties: {
      id: string;
      type: ZoneType;
      population?: number;
      compliance: number;
    };
  }>;
  metadata: {
    region: string;
    timestamp: string;
    version: string;
  };
}

export interface AgentConfig {
  id: string;
  name: string;
  enabled: boolean;
  parameters: Record<string, unknown>;
}
