from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from spatial.job_store import DEFAULT_OUTPUT_DIR, get_job_store
from spatial.synthesis.cache import LayoutCache
from spatial.synthesis.engine import SpatialSynthesisEngine
from spatial.synthesis.events import get_layout_event_bus
from spatial.synthesis.jobs import LayoutJobStatus, get_layout_job_store
from spatial.synthesis.rules import get_default_ruleset
from spatial.synthesis.utils import get_global_seed
from spatial.synthesis.worker import get_layout_worker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/spatial", tags=["spatial_layout"])


class LayoutEnqueueResponse(BaseModel):
    layout_job_id: str
    status: str


class LayoutEnqueueRequest(BaseModel):
    ruleset: Optional[str] = None
    seed: Optional[int] = None
    source_crs: Optional[str] = None
    params: Optional[Dict[str, Any]] = None


class LayoutStatusResponse(BaseModel):
    layout_job_id: str
    parent_job_id: str
    plan_id: str
    status: str
    progress: Optional[Dict[str, Any]] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    output_path: Optional[str] = None


@router.post(
    "/layout/{job_id}/{plan_id}",
    response_model=LayoutEnqueueResponse,
    status_code=202,
)
async def enqueue_layout(
    job_id: str,
    plan_id: str,
    background_tasks: BackgroundTasks,
    body: Optional[LayoutEnqueueRequest] = None,
) -> LayoutEnqueueResponse:
    """Enqueue physical layout synthesis for an existing land-use plan."""
    job_store = get_job_store()
    plan_geojson = job_store.get_plan_geojson(job_id, plan_id)
    if not plan_geojson:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id} not found for job {job_id}")

    req = body.model_dump(exclude_none=True) if body is not None else {}

    # Normalize params to store in layout job.
    # Engine expects a flat dict that may include {ruleset, seed, source_crs, params:{...}}.
    job_params: Dict[str, Any] = {}
    if isinstance(req, dict):
        job_params.update(req)
    if "params" in job_params and job_params["params"] is None:
        job_params.pop("params", None)

    # Compute the expected cache key for this request so we don't serve stale layouts.
    ruleset = get_default_ruleset()
    requested_ruleset = str(job_params.get("ruleset") or ruleset.ruleset_id)
    seed = job_params.get("seed")
    if seed is None:
        seed = SpatialSynthesisEngine.derive_seed(job_id, plan_id, requested_ruleset, get_global_seed())
    seed = int(seed)
    normalized_params = job_params.get("params") if isinstance(job_params.get("params"), dict) else job_params
    cache_key = LayoutCache(DEFAULT_OUTPUT_DIR).compute_cache_key(
        job_id=job_id,
        plan_id=plan_id,
        layout_version=SpatialSynthesisEngine.ENGINE_VERSION,
        ruleset_id=requested_ruleset,
        seed=seed,
        params=normalized_params if isinstance(normalized_params, dict) else {},
    )

    cache = LayoutCache(DEFAULT_OUTPUT_DIR)
    if cache.exists(job_id, plan_id, expected_cache_key=cache_key):
        store = get_layout_job_store()
        layout_job_id = store.create_job(job_id, plan_id, params=job_params)
        store.update(layout_job_id, LayoutJobStatus.COMPLETED, progress={"stage": "cached", "percent": 100})
        return LayoutEnqueueResponse(layout_job_id=layout_job_id, status=LayoutJobStatus.COMPLETED.value)

    store = get_layout_job_store()
    layout_job_id = store.create_job(job_id, plan_id, params=job_params)

    worker = get_layout_worker()
    asyncio.create_task(worker.submit(layout_job_id))

    return LayoutEnqueueResponse(layout_job_id=layout_job_id, status=LayoutJobStatus.QUEUED.value)


@router.get(
    "/layout/status/{layout_job_id}",
    response_model=LayoutStatusResponse,
)
async def get_layout_status(layout_job_id: str) -> LayoutStatusResponse:
    store = get_layout_job_store()
    job = store.get(layout_job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Layout job {layout_job_id} not found")

    return LayoutStatusResponse(
        layout_job_id=layout_job_id,
        parent_job_id=str(job.get("parent_job_id") or job.get("job_id") or ""),
        plan_id=str(job.get("plan_id") or ""),
        status=str(job.get("status") or ""),
        progress=job.get("progress"),
        created_at=str(job.get("created_at") or ""),
        started_at=job.get("started_at"),
        completed_at=job.get("completed_at"),
        error=job.get("error"),
        output_path=job.get("output_path"),
    )


@router.get(
    "/layout/{job_id}/{plan_id}",
)
async def get_layout(job_id: str, plan_id: str, background_tasks: BackgroundTasks) -> Any:
    """Return synthesized physical layout layers for a plan.

    Returns 200 if present, else enqueues and returns 202.
    """
    cache = LayoutCache(DEFAULT_OUTPUT_DIR)
    layout = cache.load(job_id, plan_id)
    if layout is not None:
        return {
            "job_id": job_id,
            "plan_id": plan_id,
            **layout.to_dict(),
        }

    store = get_layout_job_store()
    layout_job_id = store.create_job(job_id, plan_id, params={})

    worker = get_layout_worker()
    asyncio.create_task(worker.submit(layout_job_id))

    return JSONResponse(
        status_code=202,
        content={
            "status": "NOT_READY",
            "layout_job_id": layout_job_id,
            "job_id": job_id,
            "plan_id": plan_id,
        },
    )


@router.websocket("/layout/ws/{layout_job_id}")
async def layout_job_ws(websocket: WebSocket, layout_job_id: str) -> None:
    """WebSocket stream of layout job progress/events.

    Emits messages:
    {
      "type": "progress" | "completed" | "failed",
      "payload": {"stage": "roads", "percent": 0}
    }
    """
    await websocket.accept()

    store = get_layout_job_store()
    job = store.get(layout_job_id)
    if not job:
        try:
            await websocket.send_json({
                "type": "failed",
                "payload": {"stage": "failed", "percent": 100, "error": f"Layout job {layout_job_id} not found"},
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

    # Optional initial snapshot (additive)
    try:
        await websocket.send_json({
            "type": "status",
            "payload": {
                "status": job.get("status"),
                "progress": job.get("progress"),
                "created_at": job.get("created_at"),
                "started_at": job.get("started_at"),
                "completed_at": job.get("completed_at"),
                "error": job.get("error"),
            },
        })
    except WebSocketDisconnect:
        return

    if job.get("status") in (LayoutJobStatus.COMPLETED.value, LayoutJobStatus.FAILED.value):
        try:
            await websocket.close()
        except Exception:
            pass
        return

    bus = get_layout_event_bus()
    q = await bus.get_queue(layout_job_id)

    try:
        while True:
            evt = await q.get()
            try:
                await websocket.send_json({
                    "type": evt.type,
                    "payload": evt.payload,
                })
            except WebSocketDisconnect:
                return

            if evt.type in ("completed", "failed"):
                break
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
