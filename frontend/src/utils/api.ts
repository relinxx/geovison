// API service layer for backend communication
import {
  LandUseZone,
  Metrics,
  GeoJSONExport,
  ParcelGeoJSONExport,
  ParcelSuitabilityScore,
  SpatialGenerateRequest,
  SpatialGenerateResponse,
  OrchestratorPlanRequest,
  OrchestratorPlanResponse,
  OrchestratorStatusResponse,
  LandUsePlanRequest,
  LandUsePlanResponse,
  LandUseStatusResponse,
  LandUseResultResponse,
  LandUsePlanGeoJSON,
  LayoutEnqueueResponse,
  LayoutStatusResponse,
  LayoutGetResponse,
} from '../types';

// Use Vite env variable pattern instead of Node's `process.env`.
// Cast to `any` so we don't depend on Node typings in the frontend.
export const API_BASE_URL =
  (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000';

export function toWebSocketBaseUrl(httpBaseUrl: string): string {
  // http://localhost:8000 -> ws://localhost:8000
  // https://example.com -> wss://example.com
  if (httpBaseUrl.startsWith('https://')) {
    return `wss://${httpBaseUrl.slice('https://'.length)}`;
  }
  if (httpBaseUrl.startsWith('http://')) {
    return `ws://${httpBaseUrl.slice('http://'.length)}`;
  }
  // Fallback: assume it's already a host[:port]
  return `ws://${httpBaseUrl}`;
}

/**
 * API client for backend communication
 */
class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  private async request<T>(
    endpoint: string,
    options?: RequestInit
  ): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;

    class ApiError extends Error {
      status: number;
      statusText: string;
      detail?: string;
      rawBody?: string;

      constructor(args: {
        message: string;
        status: number;
        statusText: string;
        detail?: string;
        rawBody?: string;
      }) {
        super(args.message);
        this.name = 'ApiError';
        this.status = args.status;
        this.statusText = args.statusText;
        this.detail = args.detail;
        this.rawBody = args.rawBody;
      }
    }
    
    try {
      const response = await fetch(url, {
        ...options,
        headers: {
          'Content-Type': 'application/json',
          ...options?.headers,
        },
      });

      if (!response.ok) {
        const rawBody = await response.text();
        let detail: string | undefined;
        try {
          const parsed = JSON.parse(rawBody);
          if (parsed && typeof parsed.detail === 'string') {
            detail = parsed.detail;
          }
        } catch {
          // ignore JSON parse errors
        }

        console.error(`API Error [${response.status}]:`, rawBody);
        const message = detail
          ? `API request failed: ${response.status} ${response.statusText} - ${detail}`
          : `API request failed: ${response.status} ${response.statusText} - ${rawBody}`;
        throw new ApiError({
          message,
          status: response.status,
          statusText: response.statusText,
          detail,
          rawBody,
        });
      }

      return response.json();
    } catch (error) {
      // Handle network errors (CORS, connection refused, etc.)
      if (error instanceof TypeError && error.message.includes('fetch')) {
        console.error('Network error - is the backend running?', error);
        throw new Error(
          `Failed to connect to backend at ${url}. Please ensure the backend server is running on ${this.baseUrl}`
        );
      }
      throw error;
    }
  }

  // TODO: Integrate with FastAPI backend
  async fetchMetrics(): Promise<Metrics> {
    return this.request<Metrics>('/metrics');
  }

  // TODO: Integrate with FastAPI backend
  async fetchZones(region: string): Promise<LandUseZone[]> {
    return this.request<LandUseZone[]>(`/zones?region=${region}`);
  }

  // TODO: Integrate with FastAPI backend
  async runOptimization(zones: LandUseZone[]): Promise<LandUseZone[]> {
    return this.request<LandUseZone[]>('/optimize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ zones }),
    });
  }

  // TODO: Integrate with AI agents
  async runZoningAgent(input: unknown): Promise<unknown> {
    return this.request('/agents/zoning', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
  }

  // RAG: Ask zoning question (placeholder endpoint)
  async zoningRagAsk(payload: {
    question: string;
    apn?: string | null;
    context?: Record<string, any>;
    session_id?: string | null;
  }): Promise<{ answer: string; session_id?: string; citations?: any[] } | any> {
    // Endpoint name is a placeholder; update when backend is ready
    return this.request('/rag/zoning/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  // TODO: Integrate with AI agents
  async runEnvironmentalAgent(input: unknown): Promise<unknown> {
    return this.request('/agents/environmental', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
  }

  // TODO: Integrate with AI agents
  async runPopulationAgent(input: unknown): Promise<unknown> {
    return this.request('/agents/population', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
  }

  /**
   * D2 - Task A4/D1: Send parcel GeoJSON to backend and receive suitability scores.
   *
   * Calls the /predict_suitability endpoint which:
   * 1. Accepts parcels (GeoJSON Feature array)
   * 2. Extracts/generates features (B2)
   * 3. Calls agent.predict(df) (C5)
   * 4. Returns GeoJSON with scores in properties
   */
  async getSuitabilityScores(
    geojson: ParcelGeoJSONExport
  ): Promise<ParcelGeoJSONExport> {
    // D2: Call the actual backend endpoint
    // Backend expects: { "parcels": geojson.features }
    // Backend returns: GeoJSON FeatureCollection with scores in properties
    return this.request<ParcelGeoJSONExport>('/predict_suitability', {
      method: 'POST',
      body: JSON.stringify({ parcels: geojson.features }),
    });
  }

  /**
   * Spatial Agent: Generate spatial data (subdivisions, buffers, voronoi, grid, merge, split)
   */
  async generateSpatial(request: SpatialGenerateRequest): Promise<SpatialGenerateResponse> {
    return this.request<SpatialGenerateResponse>('/spatial/generate', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Orchestrator: Create a job plan for multi-step workflows
   */
  async createOrchestratorPlan(request: OrchestratorPlanRequest): Promise<OrchestratorPlanResponse> {
    return this.request<OrchestratorPlanResponse>('/orchestrator/plan', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Orchestrator: Get job status
   */
  async getOrchestratorStatus(jobId: string): Promise<OrchestratorStatusResponse> {
    return this.request<OrchestratorStatusResponse>(`/orchestrator/status/${jobId}`);
  }

  /**
   * Orchestrator: Execute a job plan
   */
  async executeOrchestratorJob(jobId: string): Promise<OrchestratorStatusResponse> {
    return this.request<OrchestratorStatusResponse>(`/orchestrator/execute/${jobId}`, {
      method: 'POST',
    });
  }

  /**
   * Land Use Planning: Start NSGA-II optimization job
   */
  async createLandUsePlan(request: LandUsePlanRequest): Promise<LandUsePlanResponse> {
    return this.request<LandUsePlanResponse>('/spatial/plan', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  /**
   * Land Use Planning: Get job status and progress
   */
  async getLandUsePlanStatus(jobId: string): Promise<LandUseStatusResponse> {
    return this.request<LandUseStatusResponse>(`/spatial/status/${jobId}`);
  }

  /**
   * Land Use Planning: Get optimization results
   */
  async getLandUsePlanResult(jobId: string): Promise<LandUseResultResponse> {
    return this.request<LandUseResultResponse>(`/spatial/result/${jobId}`);
  }

  /**
   * Land Use Planning: Download specific plan GeoJSON
   */
  async getLandUsePlanGeoJSON(jobId: string, planId: string): Promise<LandUsePlanGeoJSON> {
    return this.request<LandUsePlanGeoJSON>(`/spatial/geojson/${jobId}/${planId}`);
  }

  /**
   * Layout Synthesis: Enqueue layout generation for a plan
   */
  async enqueueLayout(jobId: string, planId: string): Promise<LayoutEnqueueResponse> {
    return this.request<LayoutEnqueueResponse>(`/spatial/layout/${jobId}/${planId}`, {
      method: 'POST',
      body: JSON.stringify({}),
    });
  }

  /**
   * Layout Synthesis: Get job status
   */
  async getLayoutStatus(layoutJobId: string): Promise<LayoutStatusResponse> {
    return this.request<LayoutStatusResponse>(`/spatial/layout/status/${layoutJobId}`);
  }

  /**
   * Layout Synthesis: Get layout result (200) or enqueue (202)
   */
  async getLayout(jobId: string, planId: string): Promise<LayoutGetResponse | any> {
    return this.request<any>(`/spatial/layout/${jobId}/${planId}`);
  }
}

export const apiClient = new ApiClient(API_BASE_URL);

/**
 * D2 - Convenience function for front-end usage
 */
export function getSuitabilityScores(geojson: ParcelGeoJSONExport) {
  return apiClient.getSuitabilityScores(geojson);
}

/**
 * Convenience functions for Spatial Agent
 */
export function generateSpatial(request: SpatialGenerateRequest) {
  return apiClient.generateSpatial(request);
}

export function subdivideParcels(parcels: SpatialGenerateRequest['parcels'], targetArea: number) {
  return apiClient.generateSpatial({
    parcels,
    generation_type: 'parcel_subdivision',
    parameters: { target_area: targetArea }
  });
}

export function createBufferZones(parcels: SpatialGenerateRequest['parcels'], distance: number) {
  return apiClient.generateSpatial({
    parcels,
    generation_type: 'buffer_zones',
    parameters: { distance }
  });
}

export function generateGrid(parcels: SpatialGenerateRequest['parcels'], cellSize: number) {
  return apiClient.generateSpatial({
    parcels,
    generation_type: 'grid',
    parameters: { cell_size: cellSize }
  });
}

export function generateVoronoi(parcels: SpatialGenerateRequest['parcels']) {
  return apiClient.generateSpatial({
    parcels,
    generation_type: 'voronoi'
  });
}

export function mergeParcels(parcels: SpatialGenerateRequest['parcels'], mergeBy: 'adjacency' | 'attribute' | 'threshold' = 'adjacency') {
  return apiClient.generateSpatial({
    parcels,
    generation_type: 'merge_parcels',
    parameters: { merge_by: mergeBy }
  });
}

export function splitParcels(
  parcels: SpatialGenerateRequest['parcels'], 
  splitGeometry: { type: 'LineString' | 'Polygon'; coordinates: number[][] }
) {
  return apiClient.generateSpatial({
    parcels,
    generation_type: 'split_parcels',
    parameters: { 
      split_by: 'line',
      split_geometry: splitGeometry
    }
  });
}

/**
 * Convenience functions for Orchestrator
 */
export function createOrchestratorPlan(request: OrchestratorPlanRequest) {
  return apiClient.createOrchestratorPlan(request);
}

export function getOrchestratorStatus(jobId: string) {
  return apiClient.getOrchestratorStatus(jobId);
}

export function executeOrchestratorJob(jobId: string) {
  return apiClient.executeOrchestratorJob(jobId);
}

export async function runSpatialWorkflow(parcels: SpatialGenerateRequest['parcels'], generationType: SpatialGenerateRequest['generation_type'], parameters?: SpatialGenerateRequest['parameters']) {
  // Create a plan
  const plan = await apiClient.createOrchestratorPlan({
    goal: 'spatial_generation',
    parcels,
    parameters: {
      generation_type: generationType,
      parameters
    }
  });
  
  // Execute the plan
  const result = await apiClient.executeOrchestratorJob(plan.job_id);
  return result;
}

/**
 * Convenience functions for Land Use Planning (NSGA-II Optimization)
 */
export function createLandUsePlan(request: LandUsePlanRequest) {
  return apiClient.createLandUsePlan(request);
}

export function getLandUsePlanStatus(jobId: string) {
  return apiClient.getLandUsePlanStatus(jobId);
}

export function getLandUsePlanResult(jobId: string) {
  return apiClient.getLandUsePlanResult(jobId);
}

export function getLandUsePlanGeoJSON(jobId: string, planId: string) {
  return apiClient.getLandUsePlanGeoJSON(jobId, planId);
}

/**
 * Run land-use optimization with progress polling
 * Automatically polls status until completion
 */
export async function runLandUseOptimization(
  request: LandUsePlanRequest,
  onProgress?: (status: LandUseStatusResponse) => void,
  pollIntervalMs: number = 2000
): Promise<LandUseResultResponse> {
  // Create job
  const response = await apiClient.createLandUsePlan(request);
  const jobId = response.job_id;
  
  // Poll until completion
  return new Promise((resolve, reject) => {
    const poll = async () => {
      try {
        const status = await apiClient.getLandUsePlanStatus(jobId);
        
        if (onProgress) {
          onProgress(status);
        }
        
        if (status.status === 'COMPLETED') {
          const result = await apiClient.getLandUsePlanResult(jobId);
          resolve(result);
        } else if (status.status === 'FAILED') {
          reject(new Error(status.error || 'Optimization failed'));
        } else {
          setTimeout(poll, pollIntervalMs);
        }
      } catch (error) {
        reject(error);
      }
    };
    
    poll();
  });
}
