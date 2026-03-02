"""
Orchestrator Steps - Wrapper functions for agent execution

These functions wrap existing agent logic without modifying the agents themselves.
"""
import logging
from typing import Any, Dict, List
from pathlib import Path

import pandas as pd

from agent.environment_agent.agent import SuitabilityAgent, find_default_risk_data_path
from agent.spatial_agent.spatial.config import NSGA2Config, SpatialConfig
from agent.spatial_agent.spatial.optimizer import SpatialOptimizer
from agent.spatial_agent.spatial.types import ParcelRecord
from agent.zoning_agent.rag_service import RagService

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
        model_path = find_default_risk_data_path()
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
        try:
            rag_service = RagService(persist_dir=persist_dir)
        except Exception as exc:
            placeholder_note = (
                "RAG placeholder mode: OpenAI credentials are missing or RAG is unavailable. "
                "Configure OPENAI_API_KEY (or CHROMA_OPENAI_API_KEY) and restart backend."
            )
            logger.warning(
                "[ZONING] RAG unavailable (%s). Returning placeholder zoning results.",
                exc,
            )
            return {
                "stage": "zoning",
                "parcel_count": len(parcel_ids),
                "note": placeholder_note,
                "results": [
                    {
                        "parcel_id": parcel_id,
                        "regulations_found": 1,
                        "regulations": [
                            {
                                "source": "placeholder",
                                "jurisdiction": "",
                                "section": "",
                                "text_preview": placeholder_note,
                            }
                        ],
                        "placeholder": True,
                        "reason": str(exc),
                    }
                    for parcel_id in parcel_ids
                ],
            }
        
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
    Run spatial optimization stage using the NSGA-II Spatial Agent.
    
    Parameters
    ----------
    unified_data : Dict[str, Any]
        Merged environment + zoning data
        
    Returns
    -------
    Dict[str, Any]
        Spatial stage optimization results
    """
    logger.info("[SPATIAL] Starting spatial optimization stage")
    
    try:
        unified_results = unified_data.get("unified_results", [])
        if not unified_results:
            return {
                "stage": "spatial",
                "parcel_count": 0,
                "plans": [],
                "objective_names": [],
                "note": "No merged parcel data available for spatial optimization.",
            }

        parcels: list[ParcelRecord] = []
        for index, item in enumerate(unified_results):
            parcel_id = str(item.get("parcel_id") or f"parcel-{index}")
            suitability = item.get("suitability", {}) or {}
            try:
                risk = float(suitability.get("environmental_risk", 0.0) or 0.0)
            except (TypeError, ValueError):
                risk = 0.0

            parcels.append(
                ParcelRecord(
                    parcel_id=parcel_id,
                    area_m2=1.0,  # No geometry in orchestrator payload; keep neutral area.
                    centroid_x=0.0,
                    centroid_y=0.0,
                    risk_score_norm=risk,
                    suitability={
                        "residential": float(suitability.get("residential", 0.0) or 0.0),
                        "commercial": float(suitability.get("commercial", 0.0) or 0.0),
                        "industrial": float(suitability.get("industrial", 0.0) or 0.0),
                        "green": float(suitability.get("green", 0.0) or 0.0),
                    },
                    allowed_use_codes=(),  # No parcel-level zoning codes in this stage payload yet.
                )
            )

        optimizer = SpatialOptimizer(
            config=SpatialConfig(
                nsga2=NSGA2Config(
                    population_size=40,
                    generations=30,
                    num_output_plans=5,
                    random_seed=42,
                )
            )
        )
        result = optimizer.optimize(parcels=parcels)

        plan_dicts: list[dict[str, Any]] = []
        for plan in result.plans:
            plan_dicts.append(
                {
                    "rank": plan.rank,
                    "crowding_distance": plan.crowding_distance,
                    "objectives": list(plan.objectives),
                    "assignments": [
                        {
                            "parcel_id": assignment.parcel_id,
                            "use_code": assignment.use_code,
                            "use_label": assignment.use_label,
                        }
                        for assignment in plan.assignments
                    ],
                }
            )

        logger.info(
            "[SPATIAL] Completed spatial stage for %s parcels with %s Pareto plans",
            len(parcels),
            len(plan_dicts),
        )

        return {
            "stage": "spatial",
            "parcel_count": len(parcels),
            "objective_names": list(result.objective_names),
            "plans": plan_dicts,
        }
        
    except Exception as e:
        logger.error(f"[SPATIAL] Error in spatial stage: {e}", exc_info=True)
        raise
