# Spatial Agent Implementation Plan

## Executive Summary

This document provides a comprehensive plan to implement the Spatial Agent as described in the GeoVision Spatial Agent Technical Guide PDF. The implementation will be done incrementally to avoid breaking existing functionality.

**Current Status:**
- ✅ Basic SpatialAgent class exists with subdivision and buffer methods
- ✅ FastAPI endpoint `/spatial/generate` is implemented
- ✅ Orchestrator integration is partially complete
- ⚠️ Missing: Advanced algorithms, validation, optimization, and full orchestrator integration

**Implementation Strategy:**
- Phase 1: Core enhancements (validation, error handling)
- Phase 2: Advanced algorithms (Voronoi, grid, merge, split)
- Phase 3: Optimization and caching
- Phase 4: Full orchestrator integration
- Phase 5: Testing and documentation

---

## Phase 1: Core Enhancements (Week 1)

### 1.1 Input Validation & Error Handling

**Goal:** Add robust validation to prevent invalid inputs from breaking the system.

**Files to modify:**
- `backend/agent/spatial_agent/agent.py`

**Tasks:**

#### Task 1.1.1: Add validation utilities
```python
# Add to agent.py

def _validate_parcels(self, parcels: List[Dict[str, Any]]) -> None:
    """Validate parcel GeoJSON features."""
    if not parcels:
        raise ValueError("Parcels list cannot be empty")
    
    for i, parcel in enumerate(parcels):
        if not isinstance(parcel, dict):
            raise ValueError(f"Parcel {i} must be a dictionary")
        
        if "type" not in parcel or parcel["type"] != "Feature":
            raise ValueError(f"Parcel {i} must be a GeoJSON Feature")
        
        if "geometry" not in parcel:
            raise ValueError(f"Parcel {i} missing geometry")
        
        geom = parcel["geometry"]
        if "type" not in geom or "coordinates" not in geom:
            raise ValueError(f"Parcel {i} has invalid geometry")

def _validate_parameters(
    self,
    generation_type: str,
    parameters: Dict[str, Any]
) -> None:
    """Validate parameters for specific generation types."""
    if generation_type == "parcel_subdivision":
        target_area = parameters.get("target_area", 1000.0)
        min_area = parameters.get("min_area", 100.0)
        
        if target_area <= 0:
            raise ValueError("target_area must be positive")
        if min_area <= 0:
            raise ValueError("min_area must be positive")
        if min_area > target_area:
            raise ValueError("min_area cannot exceed target_area")
    
    elif generation_type == "buffer_zones":
        distance = parameters.get("distance", 50.0)
        if distance <= 0:
            raise ValueError("buffer distance must be positive")
    
    elif generation_type == "grid":
        cell_size = parameters.get("cell_size", 100.0)
        if cell_size <= 0:
            raise ValueError("cell_size must be positive")
```

#### Task 1.1.2: Update generate() method with validation
```python
def generate(
    self,
    parcels: List[Dict[str, Any]],
    generation_type: str = "parcel_subdivision",
    parameters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Generate spatial data with validation."""
    if parameters is None:
        parameters = {}
    
    # Validate inputs
    self._validate_parcels(parcels)
    self._validate_parameters(generation_type, parameters)
    
    logger.info(f"Generating {generation_type} for {len(parcels)} parcels")
    
    try:
        # ... existing generation logic ...
    except Exception as e:
        logger.error(f"Error in spatial generation: {e}", exc_info=True)
        raise ValueError(f"Spatial generation failed: {str(e)}")
```

**Testing:**
- Test with empty parcel list
- Test with invalid GeoJSON
- Test with invalid parameters
- Test with negative values

---

### 1.2 Improve Existing Algorithms

**Goal:** Enhance subdivision and buffer algorithms with better geometry handling.

**Files to modify:**
- `backend/agent/spatial_agent/agent.py`

#### Task 1.2.1: Improve subdivision algorithm
```python
def _subdivide_parcels(
    self,
    parcels: List[Dict[str, Any]],
    parameters: Dict[str, Any]
) -> Dict[str, Any]:
    """Enhanced parcel subdivision with better geometry handling."""
    target_area = parameters.get("target_area", 1000.0)
    min_area = parameters.get("min_area", 100.0)
    method = parameters.get("method", "grid")  # grid, quadtree, or adaptive
    
    gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
    metric_crs = "EPSG:3857"
    gdf = gdf.to_crs(metric_crs)
    
    subdivided_features = []
    
    for idx, row in gdf.iterrows():
        geom = row.geometry
        area_m2 = geom.area
        
        # Handle MultiPolygon
        if isinstance(geom, MultiPolygon):
            for poly in geom.geoms:
                subdivided_features.extend(
                    self._subdivide_single_polygon(
                        poly, row, idx, target_area, min_area, method
                    )
                )
        elif isinstance(geom, Polygon):
            subdivided_features.extend(
                self._subdivide_single_polygon(
                    geom, row, idx, target_area, min_area, method
                )
            )
        else:
            logger.warning(f"Skipping unsupported geometry type: {type(geom)}")
    
    return {
        "type": "FeatureCollection",
        "features": subdivided_features
    }

def _subdivide_single_polygon(
    self,
    geom: Polygon,
    row: pd.Series,
    parent_idx: int,
    target_area: float,
    min_area: float,
    method: str
) -> List[Dict[str, Any]]:
    """Subdivide a single polygon."""
    area_m2 = geom.area
    
    if area_m2 < target_area:
        # Keep as is
        return [{
            "type": "Feature",
            "properties": {
                **row.drop("geometry").to_dict(),
                "subdivision_id": f"{parent_idx}_0",
                "parent_id": parent_idx,
                "area_m2": area_m2
            },
            "geometry": gpd.GeoSeries([geom], crs="EPSG:3857").to_crs("EPSG:4326").iloc[0].__geo_interface__
        }]
    
    # Subdivide based on method
    if method == "grid":
        return self._grid_subdivide(geom, row, parent_idx, target_area, min_area)
    elif method == "quadtree":
        return self._quadtree_subdivide(geom, row, parent_idx, target_area, min_area)
    else:
        return self._grid_subdivide(geom, row, parent_idx, target_area, min_area)
```

**Testing:**
- Test with MultiPolygon geometries
- Test with complex polygons (holes, concave shapes)
- Test with very small and very large parcels

---

## Phase 2: Advanced Algorithms (Week 2-3)

### 2.1 Implement Voronoi Diagram Generation

**Goal:** Complete Voronoi implementation with proper clipping.

**Files to modify:**
- `backend/agent/spatial_agent/agent.py`

#### Task 2.1.1: Complete Voronoi implementation
```python
def _generate_voronoi(
    self,
    parcels: List[Dict[str, Any]],
    parameters: Dict[str, Any]
) -> Dict[str, Any]:
    """Generate Voronoi diagrams with proper clipping."""
    try:
        from scipy.spatial import Voronoi
        from shapely.ops import voronoi_diagram
    except ImportError:
        raise ImportError("scipy is required for Voronoi generation")
    
    gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
    metric_crs = "EPSG:3857"
    gdf = gdf.to_crs(metric_crs)
    
    # Get centroids
    centroids = gdf.geometry.centroid
    
    # Create bounding box for clipping
    bounds = gdf.total_bounds
    buffer_pct = parameters.get("buffer_percent", 0.1)
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    
    clip_box = Polygon([
        (bounds[0] - width * buffer_pct, bounds[1] - height * buffer_pct),
        (bounds[2] + width * buffer_pct, bounds[1] - height * buffer_pct),
        (bounds[2] + width * buffer_pct, bounds[3] + height * buffer_pct),
        (bounds[0] - width * buffer_pct, bounds[3] + height * buffer_pct)
    ])
    
    # Generate Voronoi using shapely
    from shapely.geometry import MultiPoint
    points = MultiPoint([p for p in centroids])
    voronoi_polys = voronoi_diagram(points, envelope=clip_box)
    
    # Match Voronoi cells to original parcels
    features = []
    for i, (idx, row) in enumerate(gdf.iterrows()):
        if i < len(voronoi_polys.geoms):
            cell = voronoi_polys.geoms[i].intersection(clip_box)
            
            features.append({
                "type": "Feature",
                "properties": {
                    **row.drop("geometry").to_dict(),
                    "voronoi_region": i,
                    "area_m2": cell.area
                },
                "geometry": gpd.GeoSeries([cell], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
            })
    
    return {
        "type": "FeatureCollection",
        "features": features
    }
```

---

### 2.2 Implement Geometry Merge Operation

**Goal:** Add ability to merge adjacent parcels.

#### Task 2.2.1: Add merge operation
```python
def _merge_parcels(
    self,
    parcels: List[Dict[str, Any]],
    parameters: Dict[str, Any]
) -> Dict[str, Any]:
    """Merge adjacent parcels based on criteria."""
    merge_by = parameters.get("merge_by", "adjacency")  # adjacency, attribute, or threshold
    attribute = parameters.get("attribute")  # for attribute-based merging
    threshold = parameters.get("threshold", 0.0)  # for threshold-based merging
    
    gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
    metric_crs = "EPSG:3857"
    gdf = gdf.to_crs(metric_crs)
    
    if merge_by == "adjacency":
        # Merge all touching parcels
        merged_geom = unary_union(gdf.geometry)
        
        # Handle MultiPolygon result
        if isinstance(merged_geom, MultiPolygon):
            features = []
            for i, poly in enumerate(merged_geom.geoms):
                features.append({
                    "type": "Feature",
                    "properties": {
                        "merge_group": i,
                        "area_m2": poly.area,
                        "parcel_count": len(gdf)
                    },
                    "geometry": gpd.GeoSeries([poly], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
        else:
            features = [{
                "type": "Feature",
                "properties": {
                    "merge_group": 0,
                    "area_m2": merged_geom.area,
                    "parcel_count": len(gdf)
                },
                "geometry": gpd.GeoSeries([merged_geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
            }]
    
    elif merge_by == "attribute" and attribute:
        # Group by attribute and merge within groups
        features = []
        for group_val, group_df in gdf.groupby(attribute):
            merged_geom = unary_union(group_df.geometry)
            
            features.append({
                "type": "Feature",
                "properties": {
                    "merge_group": str(group_val),
                    "area_m2": merged_geom.area,
                    "parcel_count": len(group_df)
                },
                "geometry": gpd.GeoSeries([merged_geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
            })
    
    else:
        raise ValueError(f"Unsupported merge_by: {merge_by}")
    
    return {
        "type": "FeatureCollection",
        "features": features
    }
```

---

### 2.3 Implement Geometry Split Operation

**Goal:** Add ability to split parcels by lines or polygons.

#### Task 2.3.1: Add split operation
```python
def _split_parcels(
    self,
    parcels: List[Dict[str, Any]],
    parameters: Dict[str, Any]
) -> Dict[str, Any]:
    """Split parcels by lines or polygons."""
    split_by = parameters.get("split_by", "line")  # line, polygon, or grid
    split_geometry = parameters.get("split_geometry")  # GeoJSON geometry
    
    if not split_geometry:
        raise ValueError("split_geometry is required for split operation")
    
    gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
    metric_crs = "EPSG:3857"
    gdf = gdf.to_crs(metric_crs)
    
    # Convert split geometry to shapely
    from shapely.geometry import shape
    split_geom = shape(split_geometry)
    split_gdf = gpd.GeoDataFrame([{"geometry": split_geom}], crs="EPSG:4326")
    split_gdf = split_gdf.to_crs(metric_crs)
    split_geom_metric = split_gdf.geometry.iloc[0]
    
    features = []
    
    for idx, row in gdf.iterrows():
        geom = row.geometry
        
        # Split by differencing
        if split_by == "line":
            # Buffer line slightly to create cutting polygon
            buffer_dist = parameters.get("line_buffer", 1.0)
            cutter = split_geom_metric.buffer(buffer_dist)
            
            # Create two parts
            part1 = geom.difference(cutter)
            part2 = geom.intersection(cutter)
            
            parts = [part1, part2]
        
        elif split_by == "polygon":
            # Split by polygon boundary
            part1 = geom.difference(split_geom_metric)
            part2 = geom.intersection(split_geom_metric)
            
            parts = [part1, part2]
        
        else:
            raise ValueError(f"Unsupported split_by: {split_by}")
        
        # Add valid parts
        for i, part in enumerate(parts):
            if not part.is_empty and part.area > 0:
                features.append({
                    "type": "Feature",
                    "properties": {
                        **row.drop("geometry").to_dict(),
                        "split_part": i,
                        "parent_id": idx,
                        "area_m2": part.area
                    },
                    "geometry": gpd.GeoSeries([part], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
    
    return {
        "type": "FeatureCollection",
        "features": features
    }
```

---

## Phase 3: Optimization & Caching (Week 4)

### 3.1 Add Result Caching

**Goal:** Cache expensive operations to improve performance.

#### Task 3.1.1: Implement caching layer
```python
import hashlib
import json
from functools import lru_cache

class SpatialAgent:
    def __init__(self):
        self.cache = {}
        logger.info("SpatialAgent initialized with caching")
    
    def _compute_cache_key(
        self,
        parcels: List[Dict[str, Any]],
        generation_type: str,
        parameters: Dict[str, Any]
    ) -> str:
        """Compute cache key for request."""
        # Create deterministic hash of inputs
        cache_data = {
            "parcels": [p.get("id") for p in parcels],  # Use IDs only
            "generation_type": generation_type,
            "parameters": parameters
        }
        cache_str = json.dumps(cache_data, sort_keys=True)
        return hashlib.md5(cache_str.encode()).hexdigest()
    
    def generate(
        self,
        parcels: List[Dict[str, Any]],
        generation_type: str = "parcel_subdivision",
        parameters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Generate with caching."""
        if parameters is None:
            parameters = {}
        
        # Check cache
        use_cache = parameters.pop("use_cache", True)
        if use_cache:
            cache_key = self._compute_cache_key(parcels, generation_type, parameters)
            if cache_key in self.cache:
                logger.info(f"Cache hit for {generation_type}")
                return self.cache[cache_key]
        
        # Generate result
        result = self._generate_uncached(parcels, generation_type, parameters)
        
        # Store in cache
        if use_cache:
            self.cache[cache_key] = result
        
        return result
```

---

### 3.2 Add Progress Tracking

**Goal:** Track progress for long-running operations.

#### Task 3.2.1: Add progress callback
```python
from typing import Callable

def generate(
    self,
    parcels: List[Dict[str, Any]],
    generation_type: str = "parcel_subdivision",
    parameters: Optional[Dict[str, Any]] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None
) -> Dict[str, Any]:
    """Generate with progress tracking."""
    # ... validation ...
    
    total_parcels = len(parcels)
    
    for i, parcel in enumerate(parcels):
        # Process parcel
        # ...
        
        # Report progress
        if progress_callback:
            progress_callback(i + 1, total_parcels)
```

---

## Phase 4: Orchestrator Integration (Week 5)

### 4.1 Update Orchestrator to Support Spatial Operations

**Files to modify:**
- `backend/agent/orchestrator_agent/orchestrator.py`

#### Task 4.1.1: Add spatial step execution
```python
def execute_step(self, job_id: str, step_id: str) -> bool:
    """Execute a single step in the workflow."""
    if not self.can_execute_step(job_id, step_id):
        logger.warning(f"Cannot execute step {step_id} - dependencies not met")
        return False
    
    plan = self.jobs[job_id]
    step = next((s for s in plan.steps if s.step_id == step_id), None)
    
    if not step:
        return False
    
    try:
        self.update_step_status(job_id, step_id, JobStatus.RUNNING)
        
        # Execute based on agent type
        if step.agent == "spatial":
            result = self._execute_spatial_step(step)
        elif step.agent == "environment":
            result = self._execute_environment_step(step)
        elif step.agent == "zoning":
            result = self._execute_zoning_step(step)
        else:
            raise ValueError(f"Unknown agent: {step.agent}")
        
        self.update_step_status(
            job_id, step_id, JobStatus.COMPLETED, result=result
        )
        return True
        
    except Exception as e:
        logger.error(f"Step {step_id} failed: {e}", exc_info=True)
        self.update_step_status(
            job_id, step_id, JobStatus.FAILED, error=str(e)
        )
        return False

def _execute_spatial_step(self, step: JobStep) -> Dict[str, Any]:
    """Execute a spatial agent step."""
    from agent.spatial_agent.agent import SpatialAgent
    
    spatial_agent = SpatialAgent()
    
    if step.action == "generate":
        return spatial_agent.generate(
            parcels=step.parameters.get("parcels", []),
            generation_type=step.parameters.get("generation_type", "parcel_subdivision"),
            parameters=step.parameters.get("parameters", {})
        )
    else:
        raise ValueError(f"Unknown spatial action: {step.action}")
```

---

### 4.2 Add Workflow Execution Endpoint

**Files to modify:**
- `backend/main.py`

#### Task 4.2.1: Add execute endpoint
```python
@app.post("/orchestrator/execute/{job_id}", tags=["orchestrator"])
def orchestrator_execute(job_id: str) -> Dict[str, Any]:
    """
    Execute a job plan.
    
    This endpoint starts execution of a planned job. Steps are executed
    in dependency order.
    """
    try:
        orchestrator = get_orchestrator()
        plan = orchestrator.get_status(job_id)
        
        if plan is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        if plan.status != JobStatus.PLANNING:
            raise HTTPException(
                status_code=400,
                detail=f"Job {job_id} is not in planning state (current: {plan.status})"
            )
        
        # Execute steps in order
        for step in plan.steps:
            if orchestrator.can_execute_step(job_id, step.step_id):
                success = orchestrator.execute_step(job_id, step.step_id)
                if not success:
                    break
        
        # Return updated status
        return orchestrator_status(job_id)
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error executing job: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Execution error: {str(e)}")
```

---

## Phase 5: Testing & Documentation (Week 6)

### 5.1 Unit Tests

**Files to create:**
- `backend/tests/test_spatial_agent.py`

```python
import pytest
from agent.spatial_agent.agent import SpatialAgent

def test_subdivision_basic():
    """Test basic parcel subdivision."""
    agent = SpatialAgent()
    
    parcels = [{
        "type": "Feature",
        "id": "test1",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-117.0, 32.0],
                [-117.0, 32.01],
                [-116.99, 32.01],
                [-116.99, 32.0],
                [-117.0, 32.0]
            ]]
        },
        "properties": {"apn": "test1"}
    }]
    
    result = agent.generate(
        parcels=parcels,
        generation_type="parcel_subdivision",
        parameters={"target_area": 1000.0}
    )
    
    assert result["type"] == "FeatureCollection"
    assert len(result["features"]) > 0

def test_buffer_zones():
    """Test buffer zone generation."""
    agent = SpatialAgent()
    
    parcels = [{
        "type": "Feature",
        "id": "test1",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [-117.0, 32.0],
                [-117.0, 32.01],
                [-116.99, 32.01],
                [-116.99, 32.0],
                [-117.0, 32.0]
            ]]
        },
        "properties": {"apn": "test1"}
    }]
    
    result = agent.generate(
        parcels=parcels,
        generation_type="buffer_zones",
        parameters={"distance": 50.0}
    )
    
    assert result["type"] == "FeatureCollection"
    assert len(result["features"]) == 1

def test_invalid_input():
    """Test error handling for invalid inputs."""
    agent = SpatialAgent()
    
    with pytest.raises(ValueError):
        agent.generate(parcels=[], generation_type="parcel_subdivision")
```

---

### 5.2 Integration Tests

**Files to create:**
- `backend/tests/test_spatial_integration.py`

```python
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_spatial_endpoint():
    """Test spatial generation endpoint."""
    response = client.post(
        "/spatial/generate",
        json={
            "parcels": [{
                "type": "Feature",
                "id": "test1",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-117.0, 32.0],
                        [-117.0, 32.01],
                        [-116.99, 32.01],
                        [-116.99, 32.0],
                        [-117.0, 32.0]
                    ]]
                },
                "properties": {"apn": "test1"}
            }],
            "generation_type": "parcel_subdivision",
            "parameters": {"target_area": 1000.0}
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
```

---

### 5.3 Documentation Updates

**Files to update:**
- `backend/agent/spatial_agent/README.md` (create)
- `README.md` (update)

#### Task 5.3.1: Create spatial agent README
```markdown
# Spatial Agent

The Spatial Agent generates and manipulates spatial geometries for land-use planning.

## Features

- **Parcel Subdivision**: Divide parcels into smaller units
- **Buffer Zones**: Create buffer polygons around parcels
- **Voronoi Diagrams**: Generate Voronoi tessellations
- **Grid Overlay**: Create grid cells over parcels
- **Merge Operations**: Combine adjacent parcels
- **Split Operations**: Divide parcels by lines or polygons

## Usage

### Basic Subdivision

\`\`\`python
from agent.spatial_agent.agent import SpatialAgent

agent = SpatialAgent()

result = agent.generate(
    parcels=parcels_geojson,
    generation_type="parcel_subdivision",
    parameters={
        "target_area": 1000.0,  # m²
        "min_area": 100.0       # m²
    }
)
\`\`\`

### Buffer Zones

\`\`\`python
result = agent.generate(
    parcels=parcels_geojson,
    generation_type="buffer_zones",
    parameters={
        "distance": 50.0,  # meters
        "units": "meters"
    }
)
\`\`\`

## API Endpoint

POST `/spatial/generate`

Request:
\`\`\`json
{
  "parcels": [...],
  "generation_type": "parcel_subdivision",
  "parameters": {
    "target_area": 1000.0
  }
}
\`\`\`

Response:
\`\`\`json
{
  "type": "FeatureCollection",
  "features": [...]
}
\`\`\`
```

---

## Implementation Checklist

### Phase 1: Core Enhancements ✅
- [ ] Add input validation
- [ ] Add parameter validation
- [ ] Improve error handling
- [ ] Enhance subdivision algorithm
- [ ] Handle MultiPolygon geometries
- [ ] Add logging throughout

### Phase 2: Advanced Algorithms
- [ ] Complete Voronoi implementation
- [ ] Add merge operation
- [ ] Add split operation
- [ ] Add quadtree subdivision
- [ ] Add adaptive subdivision

### Phase 3: Optimization
- [ ] Implement caching layer
- [ ] Add progress tracking
- [ ] Optimize large parcel handling
- [ ] Add batch processing

### Phase 4: Orchestrator Integration
- [ ] Add spatial step execution
- [ ] Add workflow execution endpoint
- [ ] Add step result passing
- [ ] Add error propagation

### Phase 5: Testing & Documentation
- [ ] Write unit tests
- [ ] Write integration tests
- [ ] Create spatial agent README
- [ ] Update main README
- [ ] Add API documentation
- [ ] Add usage examples

---

## Risk Mitigation

### Risk 1: Breaking Existing Functionality
**Mitigation:**
- All changes are additive (no removal of existing code)
- Existing endpoints remain unchanged
- New features are opt-in via parameters
- Comprehensive testing before deployment

### Risk 2: Performance Issues
**Mitigation:**
- Implement caching for expensive operations
- Add progress tracking for long operations
- Use efficient spatial algorithms (R-tree indexing)
- Batch processing for large datasets

### Risk 3: Invalid Geometry Handling
**Mitigation:**
- Robust input validation
- Geometry repair utilities
- Graceful error handling
- Detailed error messages

---

## Dependencies

### Required (already installed):
- geopandas
- shapely
- numpy
- pandas

### Optional (for advanced features):
- scipy (for Voronoi)
- rtree (for spatial indexing)

---

## Timeline

- **Week 1**: Phase 1 (Core Enhancements)
- **Week 2-3**: Phase 2 (Advanced Algorithms)
- **Week 4**: Phase 3 (Optimization)
- **Week 5**: Phase 4 (Orchestrator Integration)
- **Week 6**: Phase 5 (Testing & Documentation)

**Total: 6 weeks**

---

## Success Criteria

1. All existing tests pass
2. New features have >80% test coverage
3. API endpoints respond within 2 seconds for typical requests
4. Documentation is complete and accurate
5. No breaking changes to existing functionality
6. Orchestrator can execute multi-step spatial workflows
