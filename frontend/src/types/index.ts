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

export interface PlanningParameters {
  /** Soil sand percentage (10-80) */
  soil_sand_pct?: number;
  /** Soil clay percentage (5-40) */
  soil_clay_pct?: number;
  /** Mean Air Quality Index (20-200) */
  aqi_mean?: number;
  /** Mean impervious surface ratio (0-1) */
  impervious_mean?: number;
}

export interface Parcel {
  id: string;
  polygon: [number, number][];
  centroid: { x: number; y: number };
  /** Optional planning parameters for this parcel */
  planningParams?: PlanningParameters;
}

export interface ParcelGeoJSONExport {
  type: 'FeatureCollection';
  features: Array<{
    type: 'Feature';
    id: string;
    geometry: {
      type: 'Polygon';
      coordinates: number[][][];
    };
    properties: {
      centroid: { x: number; y: number };
      /** Optional planning parameters for model prediction */
      soil_sand_pct?: number;
      soil_clay_pct?: number;
      aqi_mean?: number;
      impervious_mean?: number;
      /** Optional land use assignment from optimized plan */
      land_use?: LandUseAssignment;
    };
  }>;
}

export interface ParcelSuitabilityScore {
  id: string;
  score: number;
}

export interface ParcelSuitabilityScores {
  residential: number;
  commercial: number;
  industrial: number;
  green: number;
  environmental_risk?: number;
}

export interface ParcelWithScores extends Parcel {
  suitabilityScores?: ParcelSuitabilityScores;
}

/** Land use assignment for a parcel (from optimized land use plan) */
export type LandUseAssignment = 'residential' | 'commercial' | 'industrial' | 'green';

export interface ParcelLandUsePlan {
  parcelId: string;
  assignment: LandUseAssignment;
  confidence?: number;
}
