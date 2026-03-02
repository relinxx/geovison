"""API router for land-use optimization endpoints.

Exposes job-based endpoints for:
- POST /spatial/plan: Start optimization job
- GET /spatial/status/{job_id}: Check job status
- GET /spatial/result/{job_id}: Get results
- GET /spatial/geojson/{job_id}/{plan_id}: Download plan GeoJSON
"""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from spatial.job_store import get_job_store, STATUS_QUEUED, STATUS_COMPLETED
from spatial.worker import get_worker
from spatial.events import get_event_bus

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/spatial", tags=["spatial_planning"])


# Request/Response Models

class PlanRequest(BaseModel):
    """Request to start land-use optimization."""
    
    geojson: Optional[Dict[str, Any]] = Field(
        None,
        description="GeoJSON FeatureCollection with parcel data"
    )
    geojson_path: Optional[str] = Field(
        None,
        description="Server-side path to GeoJSON file (alternative to geojson)"
    )
    population: int = Field(
        50,
        ge=10,
        le=200,
        description="NSGA-II population size"
    )
    generations: int = Field(
        50,
        ge=10,
        le=200,
        description="Number of generations"
    )
    plans_to_return: int = Field(
        3,
        ge=1,
        le=10,
        description="Number of diverse plans to return (K)"
    )
    mutation_rate: float = Field(
        0.03,
        ge=0.0,
        le=1.0,
        description="Mutation probability per gene"
    )
    crossover_rate: float = Field(
        0.9,
        ge=0.0,
        le=1.0,
        description="Crossover probability"
    )
    crossover_type: str = Field(
        "uniform",
        description="Crossover type: 'uniform' or 'two_point'"
    )
    seed: Optional[int] = Field(
        None,
        description="Random seed for reproducibility"
    )
    target_green_fraction: float = Field(
        0.3,
        ge=0.0,
        le=1.0,
        description="Target green space percentage"
    )
    strict_zoning: bool = Field(
        False,
        description="If True, repair zoning violations immediately"
    )
    use_cache: bool = Field(
        True,
        description="If True, return cached results for identical inputs"
    )
    n_jobs: int = Field(
        1,
        ge=1,
        le=8,
        description="Parallel evaluation jobs"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "population": 50,
                "generations": 50,
                "plans_to_return": 3,
                "mutation_rate": 0.03,
                "seed": 42,
                "target_green_fraction": 0.3
            }
        }


class PlanResponse(BaseModel):
    """Response from starting optimization."""
    
    job_id: str
    status: str
    created_at: str
    message: str = "Job queued for execution"


class ProgressInfo(BaseModel):
    """Optimization progress information."""
    
    completed_gen: int
    total_gen: int
    best_risk: Optional[float] = None
    best_zoning: Optional[int] = None
    elapsed_time: Optional[float] = None


class StatusResponse(BaseModel):
    """Job status response."""
    
    job_id: str
    status: str
    progress: Optional[ProgressInfo] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None


class KPIs(BaseModel):
    """Plan KPIs."""
    
    risk_penalty: float
    zoning_violations: int
    fragmentation: int
    green_deviation: float


class PlanSummary(BaseModel):
    """Summary of a single plan."""
    
    plan_id: str
    kpis: KPIs
    download_url: str


class ResultResponse(BaseModel):
    """Job results response."""
    
    job_id: str
    status: str
    plans: List[PlanSummary]
    download_base_url: str
    params: Dict[str, Any]
    summary: Dict[str, Any]


class ErrorResponse(BaseModel):
    """Error response."""
    
    detail: str


# Endpoints

@router.post(
    "/plan",
    response_model=PlanResponse,
    status_code=202,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid input"},
        413: {"model": ErrorResponse, "description": "Too many parcels"},
        500: {"model": ErrorResponse, "description": "Server error"}
    }
)
async def create_plan(
    request: PlanRequest,
    background_tasks: BackgroundTasks
) -> PlanResponse:
    """Start a land-use optimization job.
    
    This endpoint accepts a GeoJSON FeatureCollection of parcels and starts
    an NSGA-II optimization to generate K alternative land-use plans.
    
    The optimization runs asynchronously. Use GET /spatial/status/{job_id}
    to check progress and GET /spatial/result/{job_id} to retrieve results.
    
    Returns 202 Accepted with job_id immediately.
    """
    try:
        # Validate input
        if not request.geojson and not request.geojson_path:
            raise HTTPException(
                status_code=400,
                detail="Either geojson or geojson_path must be provided"
            )
        
        # Check parcel count if geojson provided
        if request.geojson:
            features = request.geojson.get("features", [])
            if not features:
                raise HTTPException(
                    status_code=400,
                    detail="GeoJSON contains no features"
                )
            
            if len(features) > 20000:
                raise HTTPException(
                    status_code=413,
                    detail=f"Too many parcels: {len(features)} (max 20000). "
                           "Consider splitting into smaller regions."
                )
        
        # Build params dict
        params = {
            "geojson": request.geojson,
            "geojson_path": request.geojson_path,
            "population": request.population,
            "generations": request.generations,
            "plans_to_return": request.plans_to_return,
            "mutation_rate": request.mutation_rate,
            "crossover_rate": request.crossover_rate,
            "crossover_type": request.crossover_type,
            "seed": request.seed,
            "target_green_fraction": request.target_green_fraction,
            "strict_zoning": request.strict_zoning,
            "use_cache": request.use_cache,
            "n_jobs": request.n_jobs
        }
        
        # Create job
        job_store = get_job_store()
        job_id = job_store.create_job(params, use_cache=request.use_cache)

        # Get job timestamp
        status = job_store.get_status(job_id)
        created_at = status["created_at"] if status else ""

        # If this was a cache hit and job is already completed, don't re-run.
        if status and status.get("status") == STATUS_COMPLETED:
            return PlanResponse(
                job_id=job_id,
                status=STATUS_COMPLETED,
                created_at=created_at,
                message="Cache hit: returning existing completed job"
            )
        
        # Start background task
        worker = get_worker(job_store)
        background_tasks.add_task(worker.submit, job_id)
        
        logger.info(f"Created job {job_id}")
        
        return PlanResponse(
            job_id=job_id,
            status=STATUS_QUEUED,
            created_at=created_at,
            message="Job queued for execution"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to create job: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create job: {str(e)}"
        )


@router.websocket("/ws/{job_id}")
async def spatial_job_ws(websocket: WebSocket, job_id: str) -> None:
    """WebSocket stream of job progress/events.

    Sends JSON messages of the form:
    {
      "type": "status" | "progress" | "completed" | "failed",
      "job_id": "...",
      "payload": { ... }
    }
    """
    await websocket.accept()

    job_store = get_job_store()
    status = job_store.get_status(job_id)
    if not status:
        try:
            await websocket.send_json({
                "type": "failed",
                "job_id": job_id,
                "payload": {"status": "NOT_FOUND", "error": f"Job {job_id} not found"},
            })
        except WebSocketDisconnect:
            return
        except Exception:
            return

        try:
            await websocket.close(code=1008)
        except Exception:
            pass
        return

    # Send initial snapshot
    try:
        await websocket.send_json({
            "type": "status",
            "job_id": job_id,
            "payload": {
                "status": status.get("status"),
                "progress": status.get("progress"),
                "created_at": status.get("created_at"),
                "started_at": status.get("started_at"),
                "completed_at": status.get("completed_at"),
                "error": status.get("error"),
            },
        })
    except WebSocketDisconnect:
        return

    # If already terminal, close after snapshot
    if status.get("status") in ("COMPLETED", "FAILED"):
        try:
            await websocket.close()
        except Exception:
            pass
        return

    bus = get_event_bus()
    q = await bus.get_queue(job_id)

    try:
        while True:
            evt = await q.get()
            try:
                await websocket.send_json({
                    "type": evt.type,
                    "job_id": evt.job_id,
                    "payload": evt.payload,
                })
            except WebSocketDisconnect:
                return

            if evt.type in ("completed", "failed"):
                break
    except WebSocketDisconnect:
        return
    except Exception:
        # Best effort close
        try:
            await websocket.close()
        except Exception:
            pass
    finally:
        # Keep queue around for potential reconnects; no cleanup here.
        pass

@router.get(
    "/status/{job_id}",
    response_model=StatusResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Job not found"}
    }
)
async def get_job_status(job_id: str) -> StatusResponse:
    """Get the status of a land-use optimization job.
    
    Returns current status including:
    - QUEUED: Waiting to start
    - RUNNING: Optimization in progress (includes progress info)
    - COMPLETED: Results ready
    - FAILED: Error occurred
    """
    try:
        job_store = get_job_store()
        status = job_store.get_status(job_id)
        
        if not status:
            raise HTTPException(
                status_code=404,
                detail=f"Job {job_id} not found"
            )
        
        # Build progress info
        progress = status.get("progress", {})
        progress_info = None
        if progress:
            progress_info = ProgressInfo(
                completed_gen=progress.get("completed_gen", 0),
                total_gen=progress.get("total_gen", 100),
                best_risk=progress.get("best_risk"),
                best_zoning=progress.get("best_zoning"),
                elapsed_time=progress.get("elapsed_time")
            )
        
        return StatusResponse(
            job_id=status["job_id"],
            status=status["status"],
            progress=progress_info,
            created_at=status["created_at"],
            started_at=status.get("started_at"),
            completed_at=status.get("completed_at"),
            error=status.get("error")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to get status: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get status: {str(e)}"
        )


@router.get(
    "/result/{job_id}",
    response_model=ResultResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Job not found"},
        400: {"model": ErrorResponse, "description": "Job not completed"}
    }
)
async def get_job_result(job_id: str) -> ResultResponse:
    """Get the results of a completed land-use optimization job.
    
    Returns K plans with KPIs and download URLs.
    Each plan is a GeoJSON FeatureCollection that can be downloaded
    via GET /spatial/geojson/{job_id}/{plan_id}.
    
    Returns 400 if job is not yet COMPLETED.
    """
    try:
        job_store = get_job_store()
        
        # Check status first
        status = job_store.get_status(job_id)
        if not status:
            raise HTTPException(
                status_code=404,
                detail=f"Job {job_id} not found"
            )
        
        # Get results
        result = job_store.get_result(job_id)
        
        if not result:
            raise HTTPException(
                status_code=500,
                detail="Failed to retrieve results"
            )
        
        if result.get("status") != STATUS_COMPLETED:
            raise HTTPException(
                status_code=400,
                detail=f"Job is {result['status']}, not COMPLETED"
            )
        
        # Only log result retrieval once per job (reduce spam)
        logger.debug(f"Retrieved results for completed job {job_id}")
        
        # Convert to response model
        plans = [
            PlanSummary(
                plan_id=p["plan_id"],
                kpis=KPIs(**p["kpis"]),
                download_url=p["download_url"]
            )
            for p in result.get("plans", [])
        ]
        
        return ResultResponse(
            job_id=result["job_id"],
            status=result["status"],
            plans=plans,
            download_base_url=result["download_base_url"],
            params=result.get("params", {}),
            summary=result.get("summary", {})
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to get result: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get result: {str(e)}"
        )


@router.get(
    "/geojson/{job_id}/{plan_id}",
    responses={
        404: {"model": ErrorResponse, "description": "Plan not found"},
        400: {"model": ErrorResponse, "description": "Job not completed"}
    }
)
async def get_plan_geojson(job_id: str, plan_id: str) -> Dict[str, Any]:
    """Download a specific plan as GeoJSON.
    
    The plan includes all original parcel geometries with added properties:
    - plan_use: Assigned land use (residential, commercial, industrial, green, mixed)
    - plan_id: Plan identifier
    - kpis: Plan KPIs (risk_penalty, zoning_violations, fragmentation, green_deviation)
    
    Returns 400 if job is not COMPLETED.
    """
    try:
        job_store = get_job_store()
        
        # Get plan
        geojson = job_store.get_plan_geojson(job_id, plan_id)
        
        if not geojson:
            # Check if job exists but isn't completed
            status = job_store.get_status(job_id)
            if not status:
                raise HTTPException(
                    status_code=404,
                    detail=f"Job {job_id} not found"
                )
            
            if status["status"] != STATUS_COMPLETED:
                raise HTTPException(
                    status_code=400,
                    detail=f"Job is {status['status']}, not COMPLETED"
                )
            
            raise HTTPException(
                status_code=404,
                detail=f"Plan {plan_id} not found for job {job_id}"
            )
        
        return geojson
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to get plan GeoJSON: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get plan: {str(e)}"
        )
