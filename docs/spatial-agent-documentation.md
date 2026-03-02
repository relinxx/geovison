# Spatial Agent Documentation

## Overview

The Spatial Agent is a production-ready land-use optimization service that uses NSGA-II (Non-dominated Sorting Genetic Algorithm II) to generate multiple alternative land-use plans for urban planning scenarios.

## Architecture

### Backend Components

#### 1. Core Spatial Modules (`backend/spatial/`)

##### `geo.py` - Geometry & Parcel Management
- **Purpose**: Handles parcel parsing, adjacency graph building, and geometry validation
- **Key Classes**:
  - `Parcel`: Represents individual land parcels with geometry, allowed uses, and risk data
  - Functions: `parse_parcels()`, `build_adjacency()`, `validate_geometry()`
- **Features**:
  - GeoJSON FeatureCollection parsing
  - Adjacency graph construction for fragmentation analysis
  - Geometry validation and repair
  - Land use definitions (residential, commercial, industrial, green, mixed)

##### `objectives.py` - Multi-Objective Functions
- **Purpose**: Implements the four optimization objectives for NSGA-II
- **Objectives**:
  1. **Risk Penalty**: Minimize total risk for built-up parcels
  2. **Zoning Violations**: Minimize parcels assigned to non-allowed uses
  3. **Fragmentation**: Minimize land-use mismatches between adjacent parcels
  4. **Green Fraction Deviation**: Match target green space percentage
- **Key Functions**:
  - `evaluate_objectives()`: Computes all four objectives for a solution
  - `repair_plan()`: Fixes zoning violations if strict zoning is enabled
  - `get_plan_summary()`: Calculates detailed plan statistics

##### `nsga2.py` - NSGA-II Algorithm Implementation
- **Purpose**: Core genetic algorithm for multi-objective optimization
- **Key Classes**:
  - `Individual`: Represents a solution with chromosome and objectives
  - `NSGA2Optimizer`: Main algorithm implementation
- **Features**:
  - Non-dominated sorting for Pareto front identification
  - Crowding distance calculation for diversity preservation
  - Tournament selection, crossover, and mutation operations
  - Support for uniform and two-point crossover

##### `optimizer.py` - High-Level Optimization Interface
- **Purpose**: Coordinates data loading, NSGA-II execution, and result selection
- **Key Classes**:
  - `Plan`: Represents a complete land-use plan with KPIs and GeoJSON output
  - `LandUseOptimizer`: Main optimization orchestrator
- **Features**:
  - Progress tracking and callbacks
  - K-diverse plan selection using crowding distance
  - Summary statistics and best plan identification
  - GeoJSON export functionality

##### `job_store.py` - Job Persistence & Caching
- **Purpose**: Manages job lifecycle with SQLite for metadata and filesystem for results
- **Features**:
  - Job queuing, status tracking, and result storage
  - Intelligent caching based on input parameters hash
  - SQLite database for job metadata
  - Filesystem storage for GeoJSON outputs
  - Automatic cleanup of old jobs
- **Cache Key Components**:
  - Parcel data hash
  - Population size, generations, mutation/crossover rates
  - Target green fraction and zoning settings
  - Random seed for reproducibility

##### `worker.py` - Background Job Execution
- **Purpose**: Handles asynchronous job execution with progress tracking
- **Features**:
  - Async job processing with progress callbacks
  - Error handling and status updates
  - Integration with job store for persistence
  - Support for concurrent job execution

#### 2. API Layer (`backend/routers/spatial.py`)

##### Endpoints
- **POST `/spatial/plan`**: Start optimization job
  - Accepts GeoJSON and optimization parameters
  - Returns job ID for tracking
  - Supports up to 20,000 parcels

- **GET `/spatial/status/{job_id}`**: Check job status
  - Returns current status and progress information
  - Includes generation progress and best objectives

- **GET `/spatial/result/{job_id}`**: Get optimization results
  - Returns K diverse plans with KPIs
  - Includes download URLs for each plan

- **GET `/spatial/geojson/{job_id}/{plan_id}`**: Download plan GeoJSON
  - Returns complete plan as GeoJSON FeatureCollection
  - Includes parcel geometries with assigned land uses

#### 3. Performance Optimizations

##### Default Parameters (Optimized for Speed)
- **Population**: 50 individuals (reduced from 100)
- **Generations**: 50 generations (reduced from 100)
- **Plans to Return**: 3 plans (reduced from 8)
- **Expected Runtime**: ~4 minutes for 13,000 parcels
- **Cache Hit Time**: <1 second for identical requests

##### Caching Strategy
- Jobs are cached based on input parameters hash
- Identical requests return cached results instantly
- Cache includes parcel data, optimization settings, and random seed
- Automatic cache invalidation for different parameters

### Frontend Components

#### 1. API Client (`frontend/src/utils/api.ts`)
- **Purpose**: TypeScript client for backend API
- **Key Functions**:
  - `createLandUsePlan()`: Start optimization
  - `getLandUsePlanStatus()`: Check status
  - `getLandUsePlanResult()`: Get results
  - `runLandUseOptimization()`: Complete workflow with polling
- **Features**:
  - Automatic progress polling
  - Error handling and timeout management
  - Type-safe interfaces for all API responses

#### 2. UI Components (`frontend/src/components/sidebar/`)

##### `LandUsePlanningPanel.tsx`
- **Purpose**: Main UI for land-use optimization
- **Features**:
  - Parameter controls (population, generations, green fraction)
  - Real-time progress tracking with progress bar
  - Results display with KPIs and download options
  - Plan selection for map visualization
  - Error handling and status display

##### Integration with HomePage
- Selected plans are displayed as overlays on the parcel map
- GeoJSON data is loaded dynamically for visualization
- KPIs are displayed in the sidebar for each plan

## Usage Workflow

### 1. Data Preparation
```javascript
// GeoJSON FeatureCollection with parcel data
const geojson = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      geometry: { ... }, // Parcel polygon
      properties: {
        id: "parcel_1",
        allowed_uses: ["residential", "commercial"],
        risk_score: 0.3
      }
    }
  ]
};
```

### 2. Optimization Request
```javascript
const request = {
  geojson: parcelData,
  population: 50,           // NSGA-II population size
  generations: 50,           // Number of generations
  plans_to_return: 3,       // Number of diverse plans
  mutation_rate: 0.03,       // Mutation probability
  target_green_fraction: 0.3, // Target green space %
  strict_zoning: false,      // Enforce zoning rules
  use_cache: true,          // Use cached results
  seed: 42                  // Random seed for reproducibility
};
```

### 3. Job Execution
```javascript
// Start optimization
const response = await apiClient.createLandUsePlan(request);
const jobId = response.job_id;

// Poll for completion (handled automatically by runLandUseOptimization)
const result = await runLandUseOptimization(request, onProgress);
```

### 4. Result Processing
```javascript
// Results contain K diverse plans
result.plans.forEach(plan => {
  console.log(`Plan ${plan.plan_id}:`, plan.kpis);
  // Download GeoJSON
  const geojson = await apiClient.getLandUsePlanGeoJSON(jobId, plan.plan_id);
});
```

## Performance Characteristics

### Optimization Speed
- **13,000 parcels**: ~4 minutes with default parameters
- **5,000 parcels**: ~1.5 minutes
- **1,000 parcels**: ~20 seconds

### Memory Usage
- **Adjacency Graph**: O(n) where n = number of parcels
- **Population Memory**: O(p × n) where p = population size
- **Typical Usage**: 500MB - 2GB depending on parcel count

### Caching Benefits
- **First Run**: Full optimization time
- **Cache Hit**: <1 second response
- **Cache Storage**: SQLite DB + GeoJSON files
- **Cache Invalidation**: Automatic on parameter changes

## Configuration Options

### Backend Configuration
- **Max Parcels**: 20,000 (configurable in `routers/spatial.py`)
- **Default Parameters**: Set in `routers/spatial.py` and `optimizer.py`
- **Job Cleanup**: Automatic cleanup of jobs older than 24 hours
- **Parallel Jobs**: Configurable up to 8 concurrent evaluations

### Frontend Configuration
- **Polling Interval**: 5 seconds (optimized to reduce server load)
- **Max Polls**: 200 (safety limit to prevent infinite polling)
- **Auto-cleanup**: Intervals cleared on component unmount

## Error Handling

### Backend Errors
- **413 Too Many Parcels**: Request exceeds parcel limit
- **400 Invalid Input**: Malformed GeoJSON or parameters
- **500 Server Error**: Internal optimization failure
- **404 Not Found**: Job ID not found

### Frontend Errors
- **Network Errors**: Automatic retry with exponential backoff
- **Timeout Errors**: User-friendly error messages
- **Validation Errors**: Client-side parameter validation

## Monitoring & Debugging

### Backend Logging
- **Job Creation**: `INFO - Created job {job_id}`
- **Optimization Progress**: `INFO - Generation X/Y, Front 0 size: Z`
- **Completion**: `INFO - Optimization complete: N plans in Xs`
- **Cache Hits**: `INFO - Cache hit: returning existing job {job_id}`

### Frontend Debugging
- **Polling Status**: Console logs for polling intervals
- **Error Tracking**: Detailed error messages in UI
- **Progress Tracking**: Real-time generation progress

## Future Enhancements

### Potential Improvements
1. **Parallel Processing**: Multi-threaded objective evaluation
2. **Advanced Caching**: Redis-based distributed caching
3. **Real-time Updates**: WebSocket-based progress updates
4. **Batch Processing**: Queue system for multiple jobs
5. **Advanced Analytics**: Historical optimization metrics

### Scalability Considerations
1. **Microservices**: Separate optimization service
2. **Load Balancing**: Multiple optimization workers
3. **Database Scaling**: PostgreSQL for job metadata
4. **File Storage**: S3/MinIO for GeoJSON results

## Security Considerations

### Input Validation
- GeoJSON schema validation
- Parameter bounds checking
- SQL injection prevention in job store

### Resource Limits
- Maximum parcel count enforcement
- Memory usage monitoring
- Job timeout handling

### Access Control
- API rate limiting (future)
- Job ownership tracking (future)
- Authentication integration (future)

---

**Last Updated**: March 2, 2026
**Version**: 1.0.0
**Authors**: Spatial Agent Development Team
