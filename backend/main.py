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
import time
import uuid
import math
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.environment_agent.agent import SuitabilityAgent, find_default_risk_data_path
from agent.spatial_agent.agent import SpatialAgent
from agent.spatial_agent.spatial.config import NSGA2Config, SpatialConfig
from agent.spatial_agent.spatial.objectives import (
    default_objectives,
    make_land_use_balance_penalty,
)
from agent.spatial_agent.spatial.optimizer import SpatialOptimizer
from routers.orchestrator import router as orchestrator_router
from utils.features import FEATURE_SCHEMA, attach_features
from utils.geojson_output import build_output_geojson
from agent.zoning_agent.rag_service import RagService, ChatSessionStore
import logging


app = FastAPI(title="GeoVision Backend", version="0.1.0")

# Add CORS middleware to allow frontend requests
cors_origins_raw = os.getenv("CORS_ORIGINS", "*")
cors_origins = [origin.strip() for origin in cors_origins_raw.split(",") if origin.strip()]
if not cors_origins:
    cors_origins = ["*"]
allow_credentials = cors_origins != ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,  # In production, set CORS_ORIGINS to explicit frontend origins.
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount orchestrator routes (plan/status/result).
app.include_router(orchestrator_router)

_agent: Optional[SuitabilityAgent] = None
_rag: Optional[RagService] = None
_rag_unavailable_reason: Optional[str] = None
_chat_sessions = ChatSessionStore()
_spatial_agent: Optional[SpatialAgent] = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


@app.middleware("http")
async def spatial_request_logger(request: Request, call_next):
    tracked_paths = {"/spatial/optimize", "/api/spatial/optimize"}
    if request.url.path not in tracked_paths:
        return await call_next(request)

    started_at = time.perf_counter()
    logging.info(
        "[spatial-request] started method=%s path=%s query=%s",
        request.method,
        request.url.path,
        request.url.query,
    )
    try:
        response = await call_next(request)
    except Exception:
        logging.error(
            "[spatial-request] failed method=%s path=%s elapsed=%.3fs",
            request.method,
            request.url.path,
            time.perf_counter() - started_at,
            exc_info=True,
        )
        raise

    logging.info(
        "[spatial-request] completed method=%s path=%s status=%s elapsed=%.3fs",
        request.method,
        request.url.path,
        response.status_code,
        time.perf_counter() - started_at,
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logging.error(
        "Request validation failed: method=%s path=%s errors=%s",
        request.method,
        request.url.path,
        exc.errors(),
    )
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors()},
    )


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
        model_path = find_default_risk_data_path()
        _agent = SuitabilityAgent(model_path=model_path)
    return _agent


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


class SpatialOptimizeRequest(BaseModel):
    """
    Request schema for NSGA-II spatial land-use optimization.

    This endpoint accepts parcel GeoJSON features and optimization settings:
    - target_mix: desired land-use percentages (residential/commercial/industrial/green)
    - num_output_plans: number of Pareto plans (k) to return
    - population_size / generations: NSGA-II search controls
    """

    parcels: List[Any] = Field(
        ...,
        description="GeoJSON Feature array used as optimization candidates.",
        min_length=1,
    )
    target_mix: Dict[str, float] = Field(
        default_factory=dict,
        description="Desired land-use ratio weights keyed by use label.",
    )
    num_output_plans: int = Field(
        5,
        ge=1,
        le=20,
        description="Number of output plans (k) to return from the Pareto front.",
    )
    population_size: int = Field(
        30,
        ge=10,
        le=500,
        description="NSGA-II population size.",
    )
    generations: int = Field(
        20,
        ge=1,
        le=500,
        description="NSGA-II number of generations.",
    )
    include_adjacency: bool = Field(
        True,
        description="Whether to infer parcel adjacency and include fragmentation objective.",
    )
    adjacency_predicate: str = Field(
        "touches",
        pattern="^(touches|intersects)$",
        description="Adjacency rule: 'touches' or 'intersects'.",
    )
    debug: bool = Field(
        True,
        description="Enable detailed progress logging for diagnostics.",
    )
    progress_every_generations: int = Field(
        10,
        ge=1,
        le=100,
        description="How frequently to emit NSGA-II generation progress updates.",
    )
    interactive_mode: bool = Field(
        True,
        description="Apply interactive runtime caps for UI responsiveness.",
    )


@app.get("/health", tags=["system"])
@app.get("/api/health", tags=["system"], include_in_schema=False)
def health_check() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}


@app.post("/predict_suitability", tags=["suitability"])
@app.post("/api/predict_suitability", tags=["suitability"], include_in_schema=False)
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


def get_spatial_agent() -> SpatialAgent:
    """Get or create the SpatialAgent instance."""
    global _spatial_agent
    if _spatial_agent is None:
        _spatial_agent = SpatialAgent()
    return _spatial_agent


def _has_rag_api_key() -> bool:
    key = os.getenv("OPENAI_API_KEY") or os.getenv("CHROMA_OPENAI_API_KEY")
    return bool(str(key or "").strip())


def _build_rag_placeholder_answer(question: str, apn: Optional[str]) -> str:
    parcel_text = f" for parcel {apn}" if apn else ""
    return (
        "RAG is currently running in placeholder mode"
        f"{parcel_text} because OpenAI API credentials are not configured. "
        "Set OPENAI_API_KEY (or CHROMA_OPENAI_API_KEY) and restart the backend to enable "
        "document-grounded zoning answers. "
        f"Question received: {question}"
    )


@app.on_event("startup")
def _init_rag() -> None:
    global _rag, _rag_unavailable_reason
    # Where to persist Chroma
    backend_dir = Path(__file__).resolve().parent
    persist = backend_dir / "agent" / "zoning_agent" / "src" / "chroma_db"

    if not _has_rag_api_key():
        _rag = None
        _rag_unavailable_reason = "OPENAI_API_KEY or CHROMA_OPENAI_API_KEY not set"
        logging.info(
            "RAG startup in placeholder mode: %s.",
            _rag_unavailable_reason,
        )
        return

    try:
        _rag = RagService(persist_dir=persist)
        _rag_unavailable_reason = None
    except Exception as exc:
        _rag = None
        _rag_unavailable_reason = str(exc)
        logging.warning("RAG disabled at startup: %s", exc)
        return

    ingest_on_startup = os.getenv("RAG_INGEST_ON_STARTUP", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    if not ingest_on_startup:
        logging.info("RAG startup ingestion disabled (set RAG_INGEST_ON_STARTUP=true to enable).")
        return

    # Ingest PDFs from src/data if collection is empty
    data_dir = backend_dir / "agent" / "zoning_agent" / "src" / "data"
    try:
        # Only ingest if empty to avoid duplicate work
        if _rag.collection.count() == 0:
            _rag.ingest_dir(data_dir)
    except Exception as exc:
        logging.warning("RAG ingestion skipped: %s", exc)


@app.post("/rag/zoning/ask", tags=["rag", "zoning"])
@app.post("/api/rag/zoning/ask", tags=["rag", "zoning"], include_in_schema=False)
def zoning_rag_ask(req: ZoningRagRequest) -> Dict[str, Any]:
    """
    Zoning RAG endpoint with persistent Chroma and session-scoped parcel context.

    Behavior:
    - First message after selecting a parcel: send `apn` and `context` once.
    - Subsequent messages: omit `apn/context`; backend remembers via `session_id`.
    - If `apn` is provided later and changes, we update the session parcel context.
    """
    try:
        # Manage chat session
        sid = _chat_sessions.ensure(req.session_id)
        if req.apn and req.context is not None:
            # Update parcel selection for this session (first prompt after select/change)
            _chat_sessions.set_parcel(sid, req.apn, req.context)
        apn, parcel_ctx = _chat_sessions.get_parcel(sid)

        if _rag is None:
            reason = _rag_unavailable_reason or "RAG service unavailable"
            return {
                "answer": _build_rag_placeholder_answer(req.question, apn),
                "session_id": sid,
                "apn": apn,
                "citations": [],
                "placeholder": True,
                "reason": reason,
            }

        # Construct retrieval query using question + parcel hints
        constructed = _rag.construct_query(req.question, parcel_ctx)
        retrieved = _rag.retrieve(constructed, top_k=6, mmr=True)

        # Generate answer with parcel context + retrieved chunks
        answer = _rag.answer(req.question, parcel_ctx, retrieved)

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
        raise HTTPException(status_code=500, detail=f"RAG error: {e}")


@app.post("/spatial/generate", tags=["spatial"])
@app.post("/api/spatial/generate", tags=["spatial"], include_in_schema=False)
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
        
        spatial_agent = get_spatial_agent()
        
        result = spatial_agent.generate(
            parcels=request.parcels,
            generation_type=request.generation_type,
            parameters=request.parameters or {}
        )
        
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.error(f"Error in spatial generation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Spatial generation error: {str(e)}")


@app.post("/spatial/optimize", tags=["spatial"])
@app.post("/api/spatial/optimize", tags=["spatial"], include_in_schema=False)
def spatial_optimize(request: SpatialOptimizeRequest) -> Dict[str, Any]:
    """
    Run Spatial Agent NSGA-II optimization and return top-k generated plans.

    Request:
      POST /spatial/optimize
      {
        "parcels": [...],                     # GeoJSON Feature array
        "target_mix": {                       # optional desired percentages/weights
          "residential": 0.35,
          "commercial": 0.25,
          "industrial": 0.20,
          "green": 0.20
        },
        "num_output_plans": 5,               # k
        "population_size": 80,
        "generations": 100,
        "include_adjacency": true,
        "adjacency_predicate": "touches"
      }
    """
    try:
        started_at = time.perf_counter()
        request_id = uuid.uuid4().hex[:8]
        if not request.parcels:
            raise HTTPException(status_code=400, detail="No parcels provided")

        parcel_count = len(request.parcels)
        warnings: List[str] = []
        debug_timeline: List[Dict[str, Any]] = []

        def progress_logger(event: Dict[str, Any]) -> None:
            stage = str(event.get("stage", "unknown"))
            elapsed_seconds = float(event.get("elapsed_seconds", 0.0) or 0.0)
            entry = {
                "stage": stage,
                "elapsed_seconds": elapsed_seconds,
                "generation": event.get("generation"),
                "total_generations": event.get("total_generations"),
                "progress_ratio": event.get("progress_ratio"),
                "parcel_count": event.get("parcel_count"),
                "feature_count": event.get("feature_count"),
                "comparisons": event.get("comparisons"),
                "edge_count": event.get("edge_count"),
            }
            debug_timeline.append(entry)

            if request.debug:
                details: List[str] = [f"stage={stage}", f"elapsed={elapsed_seconds:.2f}s"]
                for key in (
                    "generation",
                    "total_generations",
                    "progress_ratio",
                    "feature_count",
                    "parcel_count",
                    "comparisons",
                    "edge_count",
                ):
                    value = event.get(key)
                    if value is not None:
                        if key == "progress_ratio":
                            try:
                                details.append(f"{key}={float(value):.2%}")
                            except (TypeError, ValueError):
                                details.append(f"{key}={value}")
                        else:
                            details.append(f"{key}={value}")
                logging.info("[spatial:%s] %s", request_id, " ".join(details))

        progress_logger(
            {
                "stage": "request_received",
                "elapsed_seconds": 0.0,
                "parcel_count": parcel_count,
            }
        )

        effective_population_size = request.population_size
        effective_generations = request.generations
        effective_include_adjacency = request.include_adjacency

        if request.interactive_mode:
            if parcel_count <= 20:
                ui_cap_population = 24
                ui_cap_generations = 12
            elif parcel_count <= 100:
                ui_cap_population = 30
                ui_cap_generations = 20
            elif parcel_count <= 400:
                ui_cap_population = 40
                ui_cap_generations = 25
            elif parcel_count <= 800:
                ui_cap_population = 35
                ui_cap_generations = 18
            else:
                ui_cap_population = 30
                ui_cap_generations = 12

            capped_population = min(effective_population_size, ui_cap_population)
            capped_generations = min(effective_generations, ui_cap_generations)
            if (
                capped_population != effective_population_size
                or capped_generations != effective_generations
            ):
                warnings.append(
                    "Interactive mode capped population/generations for faster response."
                )
            effective_population_size = capped_population
            effective_generations = capped_generations

        # Adjacency inference is O(n^2) with expensive geometry predicates.
        if effective_include_adjacency and parcel_count > 800:
            effective_include_adjacency = False
            warnings.append(
                "Adjacency disabled automatically for large parcel count to avoid long runtime."
            )

        # Keep interactive workloads bounded for UI requests.
        max_work_units = 3_000_000  # parcel_count * population_size * generations
        work_units = parcel_count * effective_population_size * effective_generations
        if work_units > max_work_units:
            scale = max_work_units / float(work_units)
            scaled_generations = max(5, int(effective_generations * scale))
            effective_generations = min(effective_generations, scaled_generations)

            work_units = parcel_count * effective_population_size * effective_generations
            if work_units > max_work_units:
                scaled_population = max(10, int(max_work_units / (parcel_count * max(1, effective_generations))))
                effective_population_size = min(effective_population_size, scaled_population)

            warnings.append(
                "Optimization settings were reduced automatically to keep response time interactive."
            )
        progress_logger(
            {
                "stage": "effective_settings",
                "elapsed_seconds": time.perf_counter() - started_at,
                "parcel_count": parcel_count,
                "population_size": effective_population_size,
                "generations": effective_generations,
                "include_adjacency": effective_include_adjacency,
            }
        )

        objectives = list(default_objectives())
        normalized_target_mix: Dict[str, float] = {}

        if request.target_mix:
            cleaned_mix: Dict[str, float] = {}
            for key, value in request.target_mix.items():
                label = str(key).strip().lower()
                try:
                    numeric_value = float(value)
                except (TypeError, ValueError):
                    continue
                if numeric_value > 0.0:
                    cleaned_mix[label] = numeric_value

            if cleaned_mix:
                total = sum(cleaned_mix.values())
                normalized_target_mix = {
                    label: value / total for label, value in cleaned_mix.items()
                }
                objectives.append(make_land_use_balance_penalty(normalized_target_mix))

        optimizer = SpatialOptimizer(
            config=SpatialConfig(
                nsga2=NSGA2Config(
                    population_size=effective_population_size,
                    generations=effective_generations,
                    num_output_plans=request.num_output_plans,
                )
            ),
            objective_functions=tuple(objectives),
        )

        result = optimizer.optimize_geojson_features(
            features=request.parcels,
            include_adjacency=effective_include_adjacency,
            adjacency_predicate=request.adjacency_predicate,
            progress_callback=progress_logger,
            progress_every_generations=request.progress_every_generations,
        )

        plans_payload: List[Dict[str, Any]] = []
        for plan in result.plans:
            crowding_distance = float(plan.crowding_distance)
            if not math.isfinite(crowding_distance):
                crowding_distance = 1e9

            objective_values: List[float] = []
            for raw_value in plan.objectives:
                numeric_value = float(raw_value)
                if not math.isfinite(numeric_value):
                    numeric_value = 1e9
                objective_values.append(numeric_value)

            plans_payload.append(
                {
                    "rank": plan.rank,
                    "crowding_distance": crowding_distance,
                    "objectives": objective_values,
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

        elapsed_seconds = time.perf_counter() - started_at
        progress_logger(
            {
                "stage": "request_completed",
                "elapsed_seconds": elapsed_seconds,
                "parcel_count": parcel_count,
                "plan_count": len(result.plans),
            }
        )
        logging.info(
            "Spatial optimize completed: request_id=%s parcels=%s pop=%s gen=%s adjacency=%s elapsed=%.2fs",
            request_id,
            parcel_count,
            effective_population_size,
            effective_generations,
            effective_include_adjacency,
            elapsed_seconds,
        )

        return {
            "parcel_count": parcel_count,
            "objective_names": list(result.objective_names),
            "plans": plans_payload,
            "settings": {
                "num_output_plans": request.num_output_plans,
                "population_size": effective_population_size,
                "generations": effective_generations,
                "include_adjacency": effective_include_adjacency,
                "adjacency_predicate": request.adjacency_predicate,
                "target_mix": normalized_target_mix,
                "elapsed_seconds": elapsed_seconds,
                "request_id": request_id,
            },
            "warnings": warnings,
            "debug_timeline": debug_timeline if request.debug else [],
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error in spatial optimization: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Spatial optimization error: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


