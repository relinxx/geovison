"""
Orchestrator Router - FastAPI endpoints for job orchestration

Provides REST API for creating and monitoring multi-stage orchestration jobs.
"""
import logging
from typing import Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from schemas.orchestrator import (
    OrchestrationPlanRequest,
    OrchestrationPlanResponse,
    JobStatusResponse,
    JobResultResponse,
    JobStepsStatus
)
from services.orchestrator_service import get_orchestrator_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/orchestrator", tags=["orchestrator"])


@router.post("/plan", response_model=OrchestrationPlanResponse)
async def create_orchestration_plan(request: OrchestrationPlanRequest):
    """
    Create a new orchestration job and start background execution.
    
    The job will execute the following stages:
    1. Environment: Predict land-use suitability (0-30%)
    2. Zoning: Retrieve zoning regulations (30-60%)
    3. Merge: Combine environment + zoning data (60-80%)
    4. Spatial: Generate spatial features (80-100%, optional)
    
    Returns immediately with job_id. Use /status/{job_id} to poll progress.
    """
    try:
        service = get_orchestrator_service()
        
        job_id = await service.create_job(
            parcel_ids=request.parcel_ids,
            enable_spatial=request.enable_spatial
        )
        
        return OrchestrationPlanResponse(
            job_id=job_id,
            status="created"
        )
        
    except Exception as e:
        logger.error(f"Error creating orchestration plan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create job: {str(e)}")


@router.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Get the current status of an orchestration job.
    
    Returns job status, progress, current stage, and individual step statuses.
    """
    try:
        service = get_orchestrator_service()
        job = await service.get_job_status(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        return JobStatusResponse(
            job_id=job.job_id,
            status=job.status,
            progress=job.progress,
            stage=job.stage,
            steps=JobStepsStatus(**job.steps.to_dict()),
            error=job.error,
            created_at=job.created_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@router.get("/result/{job_id}", response_model=JobResultResponse)
async def get_job_result(job_id: str):
    """
    Get the result of a completed orchestration job.
    
    Returns 404 if job not found.
    Returns 400 if job is not completed yet.
    """
    try:
        service = get_orchestrator_service()
        
        # This will raise ValueError if job not found or not completed
        result = await service.get_job_result(job_id)
        
        return JobResultResponse(
            status="completed",
            result=result
        )
        
    except ValueError as e:
        error_msg = str(e)
        if "not found" in error_msg:
            raise HTTPException(status_code=404, detail=error_msg)
        else:
            raise HTTPException(status_code=400, detail=error_msg)
    except Exception as e:
        logger.error(f"Error getting job result: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get result: {str(e)}")
    try:
        service = get_orchestrator_service()
        
        job_id = await service.create_job(
            parcel_ids=request.parcel_ids,
            enable_spatial=request.enable_spatial
        )
        
        return OrchestrationPlanResponse(
            job_id=job_id,
            status="created"
        )
        
    except Exception as e:
        logger.error(f"Error creating orchestration plan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create job: {str(e)}")


@router.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Get the current status of an orchestration job.
    
    Returns job status, progress, current stage, and individual step statuses.
    """
    try:
        service = get_orchestrator_service()
        job = await service.get_job_status(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        return JobStatusResponse(
            job_id=job.job_id,
            status=job.status,
            progress=job.progress,
            stage=job.stage,
            steps=JobStepsStatus(**job.steps.to_dict()),
            error=job.error,
            created_at=job.created_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")



@router.get("/result/{job_id}", response_model=JobResultResponse)
async def get_job_result(job_id: str):
    """
    Get the result of a completed orchestration job.
    
    Returns 404 if job not found.
    Returns 400 if job is not completed yet.
    """
    try:
        service = get_orchestrator_service()
        
        # This will raise ValueError if job not found or not completed
        result = await service.get_job_result(job_id)
        
        return JobResultResponse(
            status="completed",
            result=result
        )
        
    except ValueError as e:
        error_msg = str(e)
        if "not found" in error_msg:
            raise HTTPException(status_code=404, detail=error_msg)
        else:
            raise HTTPException(status_code=400, detail=error_msg)
    except Exception as e:
        logger.error(f"Error getting job result: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get result: {str(e)}")
