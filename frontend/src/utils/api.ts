// API service layer for backend communication
import {
  LandUseZone,
  Metrics,
  GeoJSONExport,
  ParcelGeoJSONExport,
  ParcelSuitabilityScore,
  SpatialOptimizeRequest,
  SpatialOptimizationResponse,
} from '../types';

// Use Vite env variable pattern instead of Node's `process.env`.
// Cast to `any` so we don't depend on Node typings in the frontend.
const API_BASE_URL =
  (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000';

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
    
    try {
      const response = await fetch(url, {
        ...options,
        headers: {
          'Content-Type': 'application/json',
          ...options?.headers,
        },
      });

      const responseText = await response.text();

      if (!response.ok) {
        console.error(`API Error [${response.status}]:`, responseText);
        throw new Error(
          `API request failed: ${response.status} ${response.statusText} - ${responseText}`
        );
      }

      try {
        return JSON.parse(responseText) as T;
      } catch (parseError: any) {
        const preview = responseText.slice(0, 280);
        throw new Error(
          `Invalid JSON response from ${endpoint}: ${parseError?.message || parseError}. Response preview: ${preview}`
        );
      }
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
   * Run Spatial Agent NSGA-II optimization and return K Pareto plans.
   */
  async optimizeSpatialPlans(
    payload: SpatialOptimizeRequest
  ): Promise<SpatialOptimizationResponse> {
    return this.request<SpatialOptimizationResponse>('/spatial/optimize', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }
}

export const apiClient = new ApiClient(API_BASE_URL);

/**
 * D2 - Convenience function for front-end usage
 */
export function getSuitabilityScores(geojson: ParcelGeoJSONExport) {
  return apiClient.getSuitabilityScores(geojson);
}


