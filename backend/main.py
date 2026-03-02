"""
GeoVision Backend API

FastAPI application providing REST endpoints for:
- Parcel suitability prediction (environmental risk analysis)
- Zoning RAG (Retrieval-Augmented Generation) chat interface
- Orchestrator agent for multi-step workflow planning
- Spatial agent for geometric data generation

Architecture:
    - Environment Agent: Provides pre-computed environmental risk scores
    - Zoning Agent: RAG-based chat for zoning regulation queries
    - Orchestrator Agent: Coordinates multi-agent workflows
    - Spatial Agent: Generates spatial data (subdivisions, buffers, etc.)
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.environment_agent.agent import SuitabilityAgent
from agent.orchestrator_agent.orchestrator import OrchestratorAgent, JobStatus
from agent.spatial_agent.agent import SpatialAgent
from routers.spatial import router as spatial_planning_router
from routers.layout import router as spatial_layout_router
from utils.features import FEATURE_SCHEMA, attach_features
from utils.geojson_output import build_output_geojson
from agent.zoning_agent.rag_service import RagService, ChatSessionStore, OpenAIAuthError
import os
import logging
try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None  # type: ignore


app = FastAPI(title="GeoVision Backend", version="0.1.0")

# Add CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_agent: Optional[SuitabilityAgent] = None
_rag: Optional[RagService] = None
_chat_sessions = ChatSessionStore()
_orchestrator: Optional[OrchestratorAgent] = None
_spatial_agent: Optional[SpatialAgent] = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


def _load_env_files() -> None:
    """Load environment variables from common locations, if python-dotenv is available."""
    if load_dotenv is None:
        return
    # Only override env vars from files if a key is missing.
    # This prevents surprising behavior when the user already set OPENAI_API_KEY
    # in their shell, while still making local `.env` work out of the box.
    override_missing = not bool(os.environ.get("OPENAI_API_KEY"))
    backend_dir = Path(__file__).resolve().parent
    # backend/.env
    load_dotenv(dotenv_path=backend_dir / ".env", override=override_missing)
    # backend/agent/zoning_agent/.env
    load_dotenv(dotenv_path=backend_dir / "agent" / "zoning_agent" / ".env", override=override_missing)
    # fallback to current working directory
    load_dotenv(override=override_missing)


def get_agent() -> SuitabilityAgent:
    """
    Get or create the SuitabilityAgent instance.
    
    Uses singleton pattern to avoid reloading model on every request.
    
    Raises
    ------
    FileNotFoundError
        If model file does not exist.
    RuntimeError
        If model fails to load.
    """
    global _agent
    if _agent is None:
        # Path is relative to backend directory (where main.py is located)
        backend_dir = Path(__file__).resolve().parent
        # Point to the SanGIS output file
        model_path = backend_dir / "agent" / "environment_agent" / "data" / "outputs" / "parcels_env_risk_clipped.geojson"
        _agent = SuitabilityAgent(model_path=model_path)
    return _agent


def get_rag() -> RagService:
    """Get or create the RagService instance (lazy init with env loading)."""
    global _rag
    if _rag is None:
        _load_env_files()
        backend_dir = Path(__file__).resolve().parent

        def _clean_api_key(val: str) -> str:
            # Be tolerant of dotenv variants that may keep quotes.
            cleaned = val.strip()
            if (cleaned.startswith('"') and cleaned.endswith('"')) or (
                cleaned.startswith("'") and cleaned.endswith("'")
            ):
                cleaned = cleaned[1:-1].strip()
            return cleaned

        # Fallback: if OPENAI_API_KEY is still missing, read it directly from .env
        if not os.environ.get("OPENAI_API_KEY"):
            env_candidates = [
                backend_dir / "agent" / "zoning_agent" / ".env",
                backend_dir / ".env",
            ]
            for env_path in env_candidates:
                try:
                    if env_path.exists():
                        for line in env_path.read_text(encoding="utf-8").splitlines():
                            if line.strip().startswith("OPENAI_API_KEY"):
                                # Support formats: KEY=val or KEY="val"
                                kv = line.split("=", 1)
                                if len(kv) == 2:
                                    val = kv[1].strip().strip('"').strip("'")
                                    if val:
                                        os.environ["OPENAI_API_KEY"] = val
                                        break
                        if os.environ.get("OPENAI_API_KEY"):
                            break
                except Exception:
                    pass

        # If still missing, fail fast with clear message
        openai_key = os.environ.get("OPENAI_API_KEY")
        if openai_key:
            openai_key = _clean_api_key(openai_key)
            os.environ["OPENAI_API_KEY"] = openai_key
        if not openai_key:
            raise HTTPException(status_code=500, detail="RAG service not initialized: missing OPENAI_API_KEY")
        # Basic validation: avoid confusing downstream errors.
        if not openai_key.strip().startswith("sk-") or len(openai_key.strip()) < 30:
            raise HTTPException(status_code=500, detail="RAG service not initialized: OPENAI_API_KEY looks invalid")

        persist = backend_dir / "agent" / "zoning_agent" / "src" / "chroma_db"
        _rag = RagService(persist_dir=persist)

        # Validate OpenAI auth once up-front so later requests fail cleanly.
        # This keeps runtime errors production-friendly and avoids opaque SDK/Chroma errors.
        try:
            _ = _rag._embed("healthcheck")
        except OpenAIAuthError as e:
            raise HTTPException(status_code=502, detail=str(e))
        # Optionally ingest PDFs if collection is empty
        data_dir = backend_dir / "agent" / "zoning_agent" / "src" / "data"
        try:
            if _rag.collection.count() == 0:
                _rag.ingest_dir(data_dir)
        except Exception:
            pass
    return _rag


class ParcelRequest(BaseModel):
    """
    Request schema for parcel suitability prediction endpoint.

    This endpoint accepts an array of GeoJSON Feature objects representing parcels
    and returns suitability scores (residential, commercial, industrial, green)
    along with environmental risk assessments.

    Examples:
        >>> request = ParcelRequest(parcels=[
        ...     {
        ...         "id": "12345",
        ...         "type": "Feature",
        ...         "geometry": {"type": "Polygon", "coordinates": [...]},
        ...         "properties": {"centroid": {"x": -117.0, "y": 32.8}}
        ...     }
        ... ])
    """

    parcels: List[Any] = Field(
        ...,
        description="Array of GeoJSON Feature objects. Each feature should have an 'id' "
        "and 'properties' dict. The 'properties' may contain optional planning parameters "
        "like 'soil_sand_pct', 'soil_clay_pct', 'aqi_mean', and 'impervious_mean'."
    )


class ZoningRagRequest(BaseModel):
    """
    Request schema for Zoning RAG (Retrieval-Augmented Generation) chat endpoint.

    This endpoint enables conversational queries about zoning regulations with context
    from selected parcels. The RAG system retrieves relevant zoning documents and
    generates answers using GPT models.

    Usage:
        - First message: Include 'apn' and 'context' to set parcel context
        - Subsequent messages: Only include 'question' and 'session_id' (context persists)
        - Changing parcel: Send new 'apn' and 'context' to update context
    """

    question: str = Field(..., description="User's zoning-related question")
    apn: Optional[str] = Field(
        None,
        description="Assessor Parcel Number (APN) of selected parcel. "
        "Include on first message or when changing selection."
    )
    context: Optional[Dict[str, Any]] = Field(
        None,
        description="Parcel properties (zoning code, jurisdiction, etc.) as context. "
        "Include on first message or when changing selection."
    )
    session_id: Optional[str] = Field(
        None,
        description="Session ID for maintaining conversation context. "
        "Omit on first message (backend generates one)."
    )


class OrchestratorPlanRequest(BaseModel):
    """
    Request schema for creating orchestrator job plans.

    The orchestrator creates multi-step workflows that coordinate different agents
    to accomplish complex goals like full land-use analysis or spatial generation.

    Supported goals:
        - "suitability_analysis": Environmental risk and suitability prediction
        - "spatial_generation": Generate spatial overlays (subdivisions, buffers, etc.)
        - "full_analysis": Complete pipeline (environment + zoning + spatial)
    """

    goal: str = Field(
        ...,
        description="Workflow goal type. Options: 'suitability_analysis', "
        "'spatial_generation', 'full_analysis'"
    )
    parcels: Optional[List[Any]] = Field(
        None,
        description="Optional array of GeoJSON Feature objects representing parcels. "
        "If omitted, the orchestrator may use default or query-based parcel sets."
    )
    parameters: Optional[Dict[str, Any]] = Field(
        None,
        description="Additional workflow parameters. Example: "
        "{'include_zoning': True, 'target_area': 1000.0}"
    )


class SpatialGenerateRequest(BaseModel):
    """
    Request schema for spatial data generation endpoint.

    Generates new spatial geometries based on input parcels using various algorithms:
    - Subdivision: Divides parcels into smaller units
    - Buffer zones: Creates buffer polygons around parcels
    - Voronoi: Generates Voronoi diagrams from parcel centroids
    - Grid: Creates grid overlay cells
    """

    parcels: List[Any] = Field(
        ...,
        description="Array of GeoJSON Feature objects representing input parcels."
    )
    generation_type: str = Field(
        "parcel_subdivision",
        description="Type of spatial generation. Options: 'parcel_subdivision', "
        "'buffer_zones', 'voronoi', 'grid'"
    )
    parameters: Optional[Dict[str, Any]] = Field(
        None,
        description="Generation-specific parameters. Examples: "
        "- subdivision: {'target_area': 1000.0, 'min_area': 100.0} "
        "- buffer: {'distance': 50.0, 'units': 'meters'} "
        "- grid: {'cell_size': 100.0, 'cell_units': 'meters'}"
    )


@app.get("/health", tags=["system"])
def health_check() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}


@app.post("/predict_suitability", tags=["suitability"])
@app.post("/predict_suitability", tags=["suitability"])
def predict_suitability(request: ParcelRequest) -> dict:
    """
    Predict land-use suitability scores for parcels based on environmental risk.
    
    This is the primary endpoint for parcel suitability analysis. It:
    
    1. Accepts parcels (GeoJSON Feature array from frontend)
    2. Extracts or generates features (uses planning parameters if provided)
    3. Calls SuitabilityAgent.predict() to get suitability scores
    4. Returns scores merged back into GeoJSON format for map visualization
    
    The suitability scores are derived from environmental risk assessments:
    - Environmental risk: 0-1 (normalized from 0-100 XGBoost predictions)
    - Residential/Commercial/Industrial/Green: 0-1 suitability scores
      computed using heuristic rules that convert risk to suitability
    
    Returns:
        GeoJSON FeatureCollection with suitability scores in each feature's properties.
        Scores include: residential, commercial, industrial, green, environmental_risk

    Request:
      POST /predict_suitability
      {
        "parcels": [  # from ParcelGeoJSONExport.features
          {
            "id": "p1",
            "type": "Feature",
            "geometry": {
              "type": "Polygon",
              "coordinates": [[[x1, y1], [x2, y2], ...]]
            },
            "properties": {
              "centroid": {"x": 73.05, "y": 31.42}
            }
          },
          ...
        ]
      }

    Response (GeoJSON FeatureCollection):
      {
        "type": "FeatureCollection",
        "features": [
          {
            "type": "Feature",
            "id": "p1",
            "geometry": {...},  # original geometry preserved
            "properties": {
              "centroid": {...},  # original properties preserved
              "residential": 0.42,  # normalized suitability scores (0-1, sum to 1.0)
              "commercial": 0.21,
              "industrial": 0.15,
              "green": 0.22
            }
          },
          ...
        ]
      }
    """
    try:
        # Step 1: Accept parcels (already in request.parcels)
        if not request.parcels:
            raise HTTPException(status_code=400, detail="No parcels provided")

        # Log request for debugging
        import logging
        logging.info(f"Received {len(request.parcels)} parcels for prediction")

        # Step 2: Extract or generate features (B2)
        features_df = attach_features(request.parcels)
        
        if features_df.empty:
            raise HTTPException(
                status_code=400, detail="Failed to extract features from parcels"
            )

        # Ensure we have all required schema features
        # Only include columns that exist in both the DataFrame and schema
        schema_keys = [k for k in FEATURE_SCHEMA.keys() if k in features_df.columns]
        if not schema_keys:
            raise HTTPException(
                status_code=400,
                detail=f"No matching features found. Expected: {list(FEATURE_SCHEMA.keys())}",
            )

        # Prepare DataFrame with parcel_id and features
        ordered_df = features_df[["parcel_id"] + schema_keys]

        # Step 3: Call agent.predict(df) (C5)
        agent = get_agent()
        results_df = agent.predict(ordered_df)

        # Step 4: Return scores (convert DataFrame to list of dicts for GeoJSON builder)
        predictions = results_df.to_dict(orient="records")

        # Build GeoJSON output with scores merged into properties (B4)
        output_geojson = build_output_geojson(request.parcels, predictions)

        return output_geojson

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except ValueError as e:
        # Handle validation errors
        import logging
        logging.error(f"Validation error: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail=f"Validation error: {str(e)}")
    except Exception as e:
        # Handle unexpected errors
        import logging
        logging.error(f"Internal server error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Internal server error: {str(e)}"
        )


def get_orchestrator() -> OrchestratorAgent:
    """Get or create the OrchestratorAgent instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = OrchestratorAgent()
    return _orchestrator


def get_spatial_agent() -> SpatialAgent:
    """Get or create the SpatialAgent instance."""
    global _spatial_agent
    if _spatial_agent is None:
        _spatial_agent = SpatialAgent()
    return _spatial_agent


# @app.on_event("startup")
# def _init_rag() -> None:
#     global _rag
#     # Where to persist Chroma
#     backend_dir = Path(__file__).resolve().parent
#     persist = backend_dir / "agent" / "zoning_agent" / "src" / "chroma_db"
#     _rag = RagService(persist_dir=persist)
#     # Ingest PDFs from src/data if collection is empty
#     data_dir = backend_dir / "agent" / "zoning_agent" / "src" / "data"
#     try:
#         # Only ingest if empty to avoid duplicate work
#         if _rag.collection.count() == 0:
#             _rag.ingest_dir(data_dir)
#     except Exception:
#         pass


@app.post("/rag/zoning/ask", tags=["rag", "zoning"])
def zoning_rag_ask(req: ZoningRagRequest) -> Dict[str, Any]:
    """
    Zoning RAG endpoint with persistent Chroma and session-scoped parcel context.

    Behavior:
    - First message after selecting a parcel: send `apn` and `context` once.
    - Subsequent messages: omit `apn/context`; backend remembers via `session_id`.
    - If `apn` is provided later and changes, we update the session parcel context.
    """
    try:
        rag = get_rag()

        # Manage chat session
        sid = _chat_sessions.ensure(req.session_id)
        if req.apn and req.context is not None:
            # Update parcel selection for this session (first prompt after select/change)
            _chat_sessions.set_parcel(sid, req.apn, req.context)
        apn, parcel_ctx = _chat_sessions.get_parcel(sid)

        # Construct retrieval query using question + parcel hints
        constructed = rag.construct_query(req.question, parcel_ctx)
        try:
            retrieved = rag.retrieve(constructed, top_k=6, mmr=True)
        except OpenAIAuthError as e:
            # Treat upstream auth as a dependency failure (frontend can prompt user to set a valid key).
            raise HTTPException(status_code=502, detail=str(e))

        # Generate answer with parcel context + retrieved chunks
        answer = rag.answer(req.question, parcel_ctx, retrieved)

        # Minimal citations
        citations = [
            {
                "source": r.metadata.get("source"),
                "start_page": r.metadata.get("start_page"),
                "end_page": r.metadata.get("end_page"),
            }
            for r in retrieved[:6]
        ]

        return {"answer": answer, "session_id": sid, "apn": apn, "citations": citations}
    except HTTPException:
        raise
    except Exception as e:
        # Never assume exception stringification works (some SDK errors can raise during __str__).
        try:
            msg = str(e)
        except Exception:
            msg = repr(e)
        raise HTTPException(status_code=500, detail=f"RAG error: {type(e).__name__}: {msg}")


@app.post("/orchestrator/plan", tags=["orchestrator"])
def orchestrator_plan(request: OrchestratorPlanRequest) -> Dict[str, Any]:
    """
    Create a job plan for orchestrating multi-agent workflows.
    
    Request:
      POST /orchestrator/plan
      {
        "goal": "suitability_analysis",  # or "spatial_generation", "full_analysis"
        "parcels": [...],  # Optional: GeoJSON features
        "parameters": {
          "include_zoning": true,
          ...
        }
      }
    
    Response:
      {
        "job_id": "uuid",
        "status": "planning",
        "steps": [
          {
            "step_id": "env_suitability",
            "agent": "environment",
            "action": "predict",
            "status": "pending",
            ...
          }
        ],
        "created_at": "2024-01-01T00:00:00"
      }
    """
    try:
        orchestrator = get_orchestrator()
        
        plan_request = {
            "goal": request.goal,
            "parcels": request.parcels or [],
            "parameters": request.parameters or {}
        }
        
        plan = orchestrator.plan(plan_request)
        
        # Convert plan to response dict
        return {
            "job_id": plan.job_id,
            "status": plan.status.value,
            "steps": [
                {
                    "step_id": step.step_id,
                    "agent": step.agent,
                    "action": step.action,
                    "parameters": step.parameters,
                    "dependencies": step.dependencies,
                    "status": step.status.value
                }
                for step in plan.steps
            ],
            "created_at": plan.created_at.isoformat()
        }
    except Exception as e:
        logging.error(f"Error creating orchestrator plan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error creating plan: {str(e)}")


@app.get("/orchestrator/status/{job_id}", tags=["orchestrator"])
def orchestrator_status(job_id: str) -> Dict[str, Any]:
    """
    Get the status of a job plan.
    
    Response:
      {
        "job_id": "uuid",
        "status": "running",  # pending, planning, running, completed, failed, cancelled
        "steps": [
          {
            "step_id": "env_suitability",
            "agent": "environment",
            "action": "predict",
            "status": "completed",
            "started_at": "2024-01-01T00:00:00",
            "completed_at": "2024-01-01T00:01:00",
            "result": {...},
            ...
          }
        ],
        "created_at": "2024-01-01T00:00:00",
        "started_at": "2024-01-01T00:00:00",
        "completed_at": null,
        "error": null
      }
    """
    try:
        orchestrator = get_orchestrator()
        plan = orchestrator.get_status(job_id)
        
        if plan is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        # Convert plan to response dict
        response = {
            "job_id": plan.job_id,
            "status": plan.status.value,
            "steps": [
                {
                    "step_id": step.step_id,
                    "agent": step.agent,
                    "action": step.action,
                    "status": step.status.value,
                    "dependencies": step.dependencies,
                    "result": step.result,
                    "error": step.error,
                    "started_at": step.started_at.isoformat() if step.started_at else None,
                    "completed_at": step.completed_at.isoformat() if step.completed_at else None
                }
                for step in plan.steps
            ],
            "created_at": plan.created_at.isoformat(),
            "started_at": plan.started_at.isoformat() if plan.started_at else None,
            "completed_at": plan.completed_at.isoformat() if plan.completed_at else None,
            "error": plan.error
        }
        
        return response
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting orchestrator status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error getting status: {str(e)}")


@app.post("/orchestrator/execute/{job_id}", tags=["orchestrator"])
def orchestrator_execute(job_id: str) -> Dict[str, Any]:
    """
    Execute a job plan.
    
    This endpoint starts execution of a planned job. Steps are executed
    in dependency order.
    
    Response:
      {
        "job_id": "uuid",
        "status": "completed",  # or "failed", "running"
        "steps": [...],
        "error": null
      }
    """
    try:
        orchestrator = get_orchestrator()
        plan = orchestrator.get_status(job_id)
        
        if plan is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        if plan.status != JobStatus.PLANNING and plan.status != JobStatus.PENDING:
            raise HTTPException(
                status_code=400,
                detail=f"Job {job_id} is not in executable state (current: {plan.status.value})"
            )
        
        # Execute steps in dependency order
        executed_steps = 0
        failed_steps = 0
        
        # Keep executing until no more steps can run
        max_iterations = len(plan.steps) * 2  # Safety limit
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            executed_this_round = 0
            
            for step in plan.steps:
                # Skip already executed steps
                if step.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.RUNNING]:
                    continue
                
                if orchestrator.can_execute_step(job_id, step.step_id):
                    success = orchestrator.execute_step(job_id, step.step_id)
                    if success:
                        executed_steps += 1
                        executed_this_round += 1
                    else:
                        failed_steps += 1
            
            # If no steps were executed this round, we're done
            if executed_this_round == 0:
                break
        
        # Return updated status
        return orchestrator_status(job_id)
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error executing job: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Execution error: {str(e)}")


@app.post("/spatial/generate", tags=["spatial"])
def spatial_generate(request: SpatialGenerateRequest) -> Dict[str, Any]:
    """
    Generate spatial data based on input parcels.
    
    Request:
      POST /spatial/generate
      {
        "parcels": [...],  # GeoJSON Feature array
        "generation_type": "parcel_subdivision",  # or "buffer_zones", "voronoi", "grid"
        "parameters": {
          "target_area": 1000.0,  # for subdivision (m²)
          "distance": 50.0,  # for buffer (meters)
          "cell_size": 100.0  # for grid (meters)
        }
      }
    
    Response:
      {
        "type": "FeatureCollection",
        "features": [...]
      }
    """
    try:
        if not request.parcels:
            raise HTTPException(status_code=400, detail="No parcels provided")
        
        if len(request.parcels) == 0:
            raise HTTPException(status_code=400, detail="Empty parcels list")
        
        spatial_agent = get_spatial_agent()
        
        result = spatial_agent.generate(
            parcels=request.parcels,
            generation_type=request.generation_type,
            parameters=request.parameters or {}
        )
        
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise  # Re-raise HTTPException as-is to preserve status code
    except Exception as e:
        logging.error(f"Error in spatial generation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Spatial generation error: {str(e)}")


# Include the spatial planning router for land-use optimization
app.include_router(spatial_planning_router)

# Include the spatial layout router for layout synthesis (additive)
app.include_router(spatial_layout_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


