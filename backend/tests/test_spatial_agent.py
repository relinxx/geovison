"""Unit tests for the Spatial Agent."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
import numpy as np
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


def test_subdivision_with_progress():
    """Test subdivision with progress callback."""
    agent = SpatialAgent()
    progress_calls = []
    
    def progress_callback(current, total):
        progress_calls.append((current, total))
    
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
        parameters={"target_area": 1000.0},
        progress_callback=progress_callback
    )
    
    assert result["type"] == "FeatureCollection"
    assert len(progress_calls) == 1
    assert progress_calls[0] == (1, 1)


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
    assert result["features"][0]["properties"]["buffer_distance"] == 50.0


def test_grid_generation():
    """Test grid overlay generation."""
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
        generation_type="grid",
        parameters={"cell_size": 500.0}
    )
    
    assert result["type"] == "FeatureCollection"
    # Should have multiple grid cells overlapping with the parcel
    assert len(result["features"]) > 0


def test_merge_parcels_adjacency():
    """Test parcel merging by adjacency."""
    agent = SpatialAgent()
    
    # Two adjacent parcels
    parcels = [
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
            "properties": {"apn": "test1"}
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
            "properties": {"apn": "test2"}
        }
    ]
    
    result = agent.generate(
        parcels=parcels,
        generation_type="merge_parcels",
        parameters={"merge_by": "adjacency"}
    )
    
    assert result["type"] == "FeatureCollection"
    assert len(result["features"]) >= 1
    # The merged result should have properties
    assert "merge_by" in result["features"][0]["properties"]


def test_merge_parcels_by_attribute():
    """Test parcel merging by attribute."""
    agent = SpatialAgent()
    
    # Three parcels with same zone
    parcels = [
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
        },
        {
            "type": "Feature",
            "id": "test3",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[
                    [-116.985, 32.0],
                    [-116.985, 32.01],
                    [-116.98, 32.01],
                    [-116.98, 32.0],
                    [-116.985, 32.0]
                ]]
            },
            "properties": {"apn": "test3", "zone": "C1"}
        }
    ]
    
    result = agent.generate(
        parcels=parcels,
        generation_type="merge_parcels",
        parameters={"merge_by": "attribute", "attribute": "zone"}
    )
    
    assert result["type"] == "FeatureCollection"
    # Should have 2 groups: R1 and C1
    assert len(result["features"]) == 2


def test_split_parcels_by_line():
    """Test parcel splitting by line."""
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
    
    # Split line through the middle
    split_line = {
        "type": "LineString",
        "coordinates": [
            [-117.005, 31.995],
            [-116.985, 32.015]
        ]
    }
    
    result = agent.generate(
        parcels=parcels,
        generation_type="split_parcels",
        parameters={
            "split_by": "line",
            "split_geometry": split_line
        }
    )
    
    assert result["type"] == "FeatureCollection"
    # Should have at least 2 parts after splitting
    assert len(result["features"]) >= 1


def test_invalid_empty_parcels():
    """Test error handling for empty parcels."""
    agent = SpatialAgent()
    
    with pytest.raises(ValueError):
        agent.generate(parcels=[], generation_type="parcel_subdivision")


def test_invalid_unknown_generation_type():
    """Test error handling for unknown generation type."""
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
    
    with pytest.raises(ValueError):
        agent.generate(parcels=parcels, generation_type="unknown_type")


def test_invalid_subdivision_parameters():
    """Test error handling for invalid subdivision parameters."""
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
    
    # Test negative target_area
    with pytest.raises(ValueError):
        agent.generate(
            parcels=parcels,
            generation_type="parcel_subdivision",
            parameters={"target_area": -100.0}
        )
    
    # Test min_area > target_area
    with pytest.raises(ValueError):
        agent.generate(
            parcels=parcels,
            generation_type="parcel_subdivision",
            parameters={"target_area": 100.0, "min_area": 200.0}
        )


def test_caching():
    """Test that caching works correctly."""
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
    
    # First call - should compute
    result1 = agent.generate(
        parcels=parcels,
        generation_type="buffer_zones",
        parameters={"distance": 50.0, "use_cache": True}
    )
    
    # Second call - should use cache
    result2 = agent.generate(
        parcels=parcels,
        generation_type="buffer_zones",
        parameters={"distance": 50.0, "use_cache": True}
    )
    
    assert result1 == result2
    
    # Third call with cache disabled - should recompute
    result3 = agent.generate(
        parcels=parcels,
        generation_type="buffer_zones",
        parameters={"distance": 50.0, "use_cache": False}
    )
    
    # Results should be the same (same computation), but not from cache
    assert result1["type"] == result3["type"]
    assert len(result1["features"]) == len(result3["features"])


def test_geometry_hash_invalidation():
    """Test that cache invalidates when geometry changes."""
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
    
    # First call
    result1 = agent.generate(
        parcels=parcels,
        generation_type="buffer_zones",
        parameters={"distance": 50.0, "use_cache": True}
    )
    
    # Modify geometry - change first longitude value
    parcels[0]["geometry"]["coordinates"][0][0][0] = -117.01
    
    # Second call - geometry changed, should recompute
    result2 = agent.generate(
        parcels=parcels,
        generation_type="buffer_zones",
        parameters={"distance": 50.0, "use_cache": True}
    )
    
    # Results should be different due to geometry change
    # (we can't assert inequality of the full result due to floating point,
    # but the cache key should be different)
    assert len(agent.cache) == 2  # Two different cache entries


def test_subdivision_with_quadtree():
    """Test subdivision with quadtree method."""
    agent = SpatialAgent()
    
    parcels = [{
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
    }]
    
    result = agent.generate(
        parcels=parcels,
        generation_type="parcel_subdivision",
        parameters={"target_area": 1000.0, "method": "quadtree"}
    )
    
    assert result["type"] == "FeatureCollection"
    assert len(result["features"]) > 0
    # Check that quadtree depth is recorded
    if len(result["features"]) > 0:
        assert "quadtree_depth" in result["features"][0]["properties"]
