"""
Orchestrator Steps - Wrapper functions for agent execution

These functions wrap existing agent logic without modifying the agents themselves.
"""
import logging
from typing import Any, Dict, List
from pathlib import Path

import pandas as pd

from agent.environment_agent.agent import SuitabilityAgent
from agent.zoning_agent.rag_service import RagService
from utils.features import attach_features

logger = logging.getLogger(__name__)


async def run_environment_stage(parcel_ids: List[str]) -> Dict[str, Any]:
    """
    Run environment suitability prediction stage.
    
    Calls the existing SuitabilityAgent to predict land-use suitability
    based on environmental risk scores.
    
    Parameters
    ----------
    parcel_ids : List[str]
        List of parcel IDs (APNs) to analyze
        
    Returns
    -------
    Dict[str, Any]
        Environment stage results with suitability scores per parcel
        
    Raises
    ------
    Exception
        If environment agent fails
    """
    logger.info(f"[ENVIRONMENT] Starting environment stage for {len(parcel_ids)} parcels")
    
    try:
        # Initialize environment agent
        backend_dir = Path(__file__).resolve().parent.parent
        model_path = backend_dir / "agent" / "environment_agent" / "data" / "outputs" / "parcels_env_risk_clipped.geojson"
        agent = SuitabilityAgent(model_path=model_path)
        
        # Create DataFrame with parcel IDs
        parcels_df = pd.DataFrame({"parcel_id": parcel_ids})
        
        # Run prediction
        results_df = agent.predict(parcels_df)
        
        # Convert to dictionary format
        results = results_df.to_dict(orient="records")
        
        logger.info(f"[ENVIRONMENT] Completed environment stage with {len(results)} results")
        
        return {
            "stage": "environment",
            "parcel_count": len(parcel_ids),
            "results": results
        }
        
    except Exception as e:
        logger.error(f"[ENVIRONMENT] Error in environment stage: {e}", exc_info=True)
        raise


async def run_zoning_stage(parcel_ids: List[str]) -> Dict[str, Any]:
    """
    Run zoning regulation retrieval stage.
    
    For each parcel, retrieves relevant zoning regulations using RAG.
    This is a simplified version that retrieves general zoning info.
    
    Parameters
    ----------
    parcel_ids : List[str]
        List of parcel IDs (APNs) to analyze
        
    Returns
    -------
    Dict[str, Any]
        Zoning stage results with regulation summaries per parcel
        
    Raises
    ------
    Exception
        If zoning agent fails
    """
    logger.info(f"[ZONING] Starting zoning stage for {len(parcel_ids)} parcels")
    
    try:
        # Initialize RAG service
        backend_dir = Path(__file__).resolve().parent.parent
        persist_dir = backend_dir / "agent" / "zoning_agent" / "src" / "chroma_db"
        rag_service = RagService(persist_dir=persist_dir)
        
        # For orchestrator, we retrieve general zoning info for each parcel
        # In a full implementation, this would query parcel metadata first
        zoning_results = []
        
        for parcel_id in parcel_ids:
            try:
                # Generic query for zoning regulations
                query = f"What are the zoning regulations for parcel {parcel_id}?"
                
                # Retrieve relevant chunks (no specific parcel context in orchestrator)
                retrieved = rag_service.retrieve(query, top_k=3, mmr=False)
                
                # Extract basic info from retrieved chunks
                regulations = []
                for chunk in retrieved:
                    regulations.append({
                        "source": chunk.metadata.get("source", ""),
                        "jurisdiction": chunk.metadata.get("jurisdiction", ""),
                        "section": chunk.metadata.get("section", ""),
                        "text_preview": chunk.text[:200] + "..." if len(chunk.text) > 200 else chunk.text
                    })
                
                zoning_results.append({
                    "parcel_id": parcel_id,
                    "regulations_found": len(regulations),
                    "regulations": regulations
                })
                
            except Exception as e:
                logger.warning(f"[ZONING] Error processing parcel {parcel_id}: {e}")
                zoning_results.append({
                    "parcel_id": parcel_id,
                    "regulations_found": 0,
                    "regulations": [],
                    "error": str(e)
                })
        
        logger.info(f"[ZONING] Completed zoning stage with {len(zoning_results)} results")
        
        return {
            "stage": "zoning",
            "parcel_count": len(parcel_ids),
            "results": zoning_results
        }
        
    except Exception as e:
        logger.error(f"[ZONING] Error in zoning stage: {e}", exc_info=True)
        raise


async def merge_outputs(env_data: Dict[str, Any], zoning_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge environment and zoning outputs into unified parcel context.
    
    Combines suitability scores with zoning regulations for each parcel.
    
    Parameters
    ----------
    env_data : Dict[str, Any]
        Environment stage results
    zoning_data : Dict[str, Any]
        Zoning stage results
        
    Returns
    -------
    Dict[str, Any]
        Merged results with unified parcel context
    """
    logger.info("[MERGE] Starting merge stage")
    
    try:
        # Create lookup dictionaries
        env_lookup = {r["parcel_id"]: r for r in env_data.get("results", [])}
        zoning_lookup = {r["parcel_id"]: r for r in zoning_data.get("results", [])}
        
        # Merge data for each parcel
        merged_results = []
        all_parcel_ids = set(env_lookup.keys()) | set(zoning_lookup.keys())
        
        for parcel_id in all_parcel_ids:
            env_result = env_lookup.get(parcel_id, {})
            zoning_result = zoning_lookup.get(parcel_id, {})
            
            merged = {
                "parcel_id": parcel_id,
                "suitability": {
                    "residential": env_result.get("residential", 0.0),
                    "commercial": env_result.get("commercial", 0.0),
                    "industrial": env_result.get("industrial", 0.0),
                    "green": env_result.get("green", 0.0),
                    "environmental_risk": env_result.get("environmental_risk", 0.0)
                },
                "zoning": {
                    "regulations_found": zoning_result.get("regulations_found", 0),
                    "regulations": zoning_result.get("regulations", [])
                }
            }
            
            merged_results.append(merged)
        
        logger.info(f"[MERGE] Completed merge stage with {len(merged_results)} unified parcels")
        
        return {
            "stage": "merge",
            "parcel_count": len(merged_results),
            "unified_results": merged_results
        }
        
    except Exception as e:
        logger.error(f"[MERGE] Error in merge stage: {e}", exc_info=True)
        raise


async def run_spatial_stage(unified_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run spatial generation stage (placeholder).
    
    This is a stub for future spatial agent integration.
    Currently returns a placeholder response.
    
    Parameters
    ----------
    unified_data : Dict[str, Any]
        Merged environment + zoning data
        
    Returns
    -------
    Dict[str, Any]
        Spatial stage results (placeholder)
    """
    logger.info("[SPATIAL] Starting spatial stage (placeholder)")
    
    try:
        # Placeholder implementation
        # In production, this would call the SpatialAgent
        parcel_count = unified_data.get("parcel_count", 0)
        
        logger.info(f"[SPATIAL] Completed spatial stage (placeholder) for {parcel_count} parcels")
        
        return {
            "stage": "spatial",
            "parcel_count": parcel_count,
            "spatial_features_generated": 0,
            "note": "Spatial stage is currently a placeholder. Enable with enable_spatial=true in future versions."
        }
        
    except Exception as e:
        logger.error(f"[SPATIAL] Error in spatial stage: {e}", exc_info=True)
        raise
