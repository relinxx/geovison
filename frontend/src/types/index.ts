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

// Layout Synthesis Types (Spatial Synthesis Engine)

export type LayoutProgressStage =
  | 'roads'
  | 'blocks'
  | 'plots'
  | 'buildings'
  | 'green'
  | 'density'
  | 'networks'
  | 'cached'
  | 'failed';

export interface LayoutEnqueueResponse {
  layout_job_id: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | string;
}

export interface LayoutStatusResponse {
  layout_job_id: string;
  parent_job_id: string;
  plan_id: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | string;
  progress?: {
    stage?: LayoutProgressStage | string;
    percent?: number;
    [key: string]: any;
  };
  created_at: string;
  started_at?: string;
  completed_at?: string;
  error?: string;
  output_path?: string;
}

export interface LayoutGetResponse {
  job_id: string;
  plan_id: string;
  layers: Record<string, any>;
  metadata?: Record<string, any>;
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

// Spatial Agent Types
export type SpatialGenerationType = 
  | 'parcel_subdivision' 
  | 'buffer_zones' 
  | 'voronoi' 
  | 'grid' 
  | 'merge_parcels' 
  | 'split_parcels';

export interface SpatialParameters {
  // Subdivision
  target_area?: number;
  min_area?: number;
  method?: 'grid' | 'quadtree';
  // Buffer
  distance?: number;
  // Grid
  cell_size?: number;
  cell_units?: 'meters' | 'feet';
  // Merge
  merge_by?: 'adjacency' | 'attribute' | 'threshold';
  attribute?: string;
  threshold?: number;
  // Split
  split_by?: 'line' | 'polygon';
  split_geometry?: {
    type: 'LineString' | 'Polygon';
    coordinates: number[][];
  };
  // Caching
  use_cache?: boolean;
}

export interface SpatialGenerateRequest {
  parcels: Array<{
    type: 'Feature';
    id?: string;
    geometry: {
      type: 'Polygon';
      coordinates: number[][][];
    };
    properties?: Record<string, any>;
  }>;
  generation_type: SpatialGenerationType;
  parameters?: SpatialParameters;
}

export interface SpatialGenerateResponse {
  type: 'FeatureCollection';
  features: Array<{
    type: 'Feature';
    geometry: {
      type: 'Polygon' | 'MultiPolygon';
      coordinates: number[][][] | number[][][][];
    };
    properties: Record<string, any>;
  }>;
}

// Orchestrator Types
export interface OrchestratorPlanRequest {
  parcels?: SpatialGenerateRequest['parcels'];
  goal: 'suitability_analysis' | 'spatial_generation' | 'full_analysis';
  parameters?: Record<string, any>;
}

export interface OrchestratorPlanResponse {
  job_id: string;
  status: 'pending' | 'planning' | 'running' | 'completed' | 'failed' | 'cancelled';
  steps: Array<{
    step_id: string;
    agent: string;
    action: string;
    parameters: Record<string, any>;
    dependencies: string[];
    status: string;
  }>;
  created_at: string;
}

export interface OrchestratorStatusResponse {
  job_id: string;
  status: string;
  steps: Array<{
    step_id: string;
    agent: string;
    action: string;
    status: string;
    result?: Record<string, any>;
    error?: string;
    started_at?: string;
    completed_at?: string;
  }>;
  created_at: string;
  started_at?: string;
  completed_at?: string;
  error?: string;
}

// Land Use Planning Types (NSGA-II Optimization)

export interface LandUseKPIs {
  risk_penalty: number;
  zoning_violations: number;
  fragmentation: number;
  green_deviation: number;
}

export interface LandUsePlanSummary {
  plan_id: string;
  kpis: LandUseKPIs;
  download_url: string;
}

export interface LandUsePlanRequest {
  geojson?: SpatialGenerateResponse;
  geojson_path?: string;
  population?: number;
  generations?: number;
  plans_to_return?: number;
  mutation_rate?: number;
  crossover_rate?: number;
  crossover_type?: 'uniform' | 'two_point';
  seed?: number;
  target_green_fraction?: number;
  strict_zoning?: boolean;
  use_cache?: boolean;
  n_jobs?: number;
}

export interface LandUsePlanResponse {
  job_id: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  created_at: string;
  message?: string;
}

export interface LandUseProgressInfo {
  completed_gen: number;
  total_gen: number;
  best_risk?: number;
  best_zoning?: number;
  elapsed_time?: number;
}

export interface LandUseStatusResponse {
  job_id: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  progress?: LandUseProgressInfo;
  created_at: string;
  started_at?: string;
  completed_at?: string;
  error?: string;
}

export interface LandUseResultResponse {
  job_id: string;
  status: string;
  plans: LandUsePlanSummary[];
  download_base_url: string;
  params: Record<string, any>;
  summary: {
    num_parcels?: number;
    num_plans?: number;
    objectives?: Record<string, { min: number; max: number; mean: number; median: number }>;
  };
}

export interface LandUsePlanGeoJSON {
  type: 'FeatureCollection';
  features: Array<{
    type: 'Feature';
    properties: {
      parcel_id: string;
      area: number;
      risk_score: number;
      allowed_uses: string[];
      plan_use: LandUseAssignment;
      plan_id: string;
      kpis: LandUseKPIs;
      [key: string]: any;
    };
    geometry: {
      type: 'Polygon' | 'MultiPolygon';
      coordinates: number[][][] | number[][][][];
    };
  }>;
  properties: {
    plan_id: string;
    kpis: LandUseKPIs;
    rank: number;
    crowding_distance: number;
    summary: Record<string, any>;
  };
}
