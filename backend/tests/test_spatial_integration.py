"""Integration tests for Spatial Agent and Orchestrator."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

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
    assert len(data["features"]) > 0


def test_spatial_endpoint_buffer():
    """Test spatial buffer endpoint."""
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
            "generation_type": "buffer_zones",
            "parameters": {"distance": 50.0}
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 1


def test_spatial_endpoint_invalid_input():
    """Test spatial endpoint with invalid input."""
    response = client.post(
        "/spatial/generate",
        json={
            "parcels": [],  # Empty parcels
            "generation_type": "parcel_subdivision",
            "parameters": {"target_area": 1000.0}
        }
    )
    
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower() or "parcels" in response.json()["detail"].lower()


def test_spatial_endpoint_merge():
    """Test spatial merge endpoint."""
    response = client.post(
        "/spatial/generate",
        json={
            "parcels": [
                {
                    "type": "Feature",
                    "id": "test1",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-117.0, 32.0],
                            [-117.0, 32.01],
                            [-116.995, 32.01],
                            [-116.995, 32.0],
                            [-117.0, 32.0]
                        ]]
                    },
                    "properties": {"apn": "test1", "zone": "R1"}
                },
                {
                    "type": "Feature",
                    "id": "test2",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-116.995, 32.0],
                            [-116.995, 32.01],
                            [-116.99, 32.01],
                            [-116.99, 32.0],
                            [-116.995, 32.0]
                        ]]
                    },
                    "properties": {"apn": "test2", "zone": "R1"}
                }
            ],
            "generation_type": "merge_parcels",
            "parameters": {"merge_by": "adjacency"}
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"


def test_spatial_endpoint_split():
    """Test spatial split endpoint."""
    split_line = {
        "type": "LineString",
        "coordinates": [
            [-117.005, 31.995],
            [-116.985, 32.015]
        ]
    }
    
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
            "generation_type": "split_parcels",
            "parameters": {
                "split_by": "line",
                "split_geometry": split_line
            }
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"


def test_orchestrator_plan():
    """Test orchestrator planning endpoint."""
    response = client.post(
        "/orchestrator/plan",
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
            "goal": "spatial_generation",
            "parameters": {
                "generation_type": "parcel_subdivision",
                "target_area": 1000.0
            }
        }
    )
    
    assert response.status_code == 200
    plan = response.json()
    assert "job_id" in plan
    assert "steps" in plan
    assert plan["status"] == "planning"


def test_orchestrator_workflow():
    """Test orchestrator planning and execution."""
    # Create a plan
    response = client.post(
        "/orchestrator/plan",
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
            "goal": "spatial_generation",
            "parameters": {
                "generation_type": "parcel_subdivision",
                "target_area": 1000.0
            }
        }
    )
    
    assert response.status_code == 200
    plan = response.json()
    job_id = plan["job_id"]
    
    # Execute the plan
    response = client.post(f"/orchestrator/execute/{job_id}")
    assert response.status_code == 200
    
    result = response.json()
    assert result["status"] in ["completed", "failed", "running"]


def test_orchestrator_status():
    """Test orchestrator status endpoint."""
    # Create a plan
    response = client.post(
        "/orchestrator/plan",
        json={
            "parcels": [],
            "goal": "spatial_generation",
            "parameters": {}
        }
    )
    
    assert response.status_code == 200
    plan = response.json()
    job_id = plan["job_id"]
    
    # Get status
    response = client.get(f"/orchestrator/status/{job_id}")
    assert response.status_code == 200
    
    status = response.json()
    assert status["job_id"] == job_id
    assert "steps" in status


def test_orchestrator_execute_nonexistent_job():
    """Test executing a nonexistent job."""
    response = client.post("/orchestrator/execute/nonexistent-job-id")
    assert response.status_code == 404


def test_orchestrator_invalid_job_state():
    """Test executing a job that's not in planning state."""
    # Create a plan
    response = client.post(
        "/orchestrator/plan",
        json={
            "parcels": [],
            "goal": "spatial_generation",
            "parameters": {}
        }
    )
    
    assert response.status_code == 200
    plan = response.json()
    job_id = plan["job_id"]
    
    # Execute once
    response = client.post(f"/orchestrator/execute/{job_id}")
    assert response.status_code == 200
    
    # Try to execute again - should fail since job is no longer in planning state
    response = client.post(f"/orchestrator/execute/{job_id}")
    # Should get 400 since job is already executed
    assert response.status_code == 400


def test_spatial_endpoint_grid():
    """Test spatial grid endpoint."""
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
                        [-117.0, 32.02],
                        [-116.98, 32.02],
                        [-116.98, 32.0],
                        [-117.0, 32.0]
                    ]]
                },
                "properties": {"apn": "test1"}
            }],
            "generation_type": "grid",
            "parameters": {"cell_size": 500.0}
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) > 0


def test_spatial_endpoint_voronoi():
    """Test spatial Voronoi endpoint."""
    response = client.post(
        "/spatial/generate",
        json={
            "parcels": [
                {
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
                },
                {
                    "type": "Feature",
                    "id": "test2",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-116.98, 32.0],
                            [-116.98, 32.01],
                            [-116.97, 32.01],
                            [-116.97, 32.0],
                            [-116.98, 32.0]
                        ]]
                    },
                    "properties": {"apn": "test2"}
                }
            ],
            "generation_type": "voronoi",
            "parameters": {"buffer_percent": 0.2}
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 2
    # Each feature should have a voronoi_region
    for feat in data["features"]:
        assert "voronoi_region" in feat["properties"]
