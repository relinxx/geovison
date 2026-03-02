"""Background worker for land-use optimization jobs.

Handles async job execution with progress tracking.
"""

import asyncio
import logging
import time
from typing import Any, Callable, Dict, Optional

from spatial.geo import parse_parcels, Parcel
from spatial.optimizer import LandUseOptimizer
from spatial.job_store import JobStore, STATUS_QUEUED, STATUS_RUNNING, STATUS_COMPLETED, STATUS_FAILED
from spatial.events import get_event_bus

logger = logging.getLogger(__name__)


async def run_job(
    job_id: str,
    job_store: JobStore,
    progress_callback: Optional[Callable[[int, int, Dict], None]] = None
) -> bool:
    """Run a land-use optimization job.
    
    This is the main worker function that:
    1. Loads job parameters
    2. Parses input parcels
    3. Runs NSGA-II optimization
    4. Stores results
    5. Updates job status
    
    Args:
        job_id: Job UUID
        job_store: JobStore instance
        progress_callback: Optional progress callback (gen, total, info)
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Starting job {job_id}")
    event_bus = get_event_bus()
    
    try:
        # Get job params
        job_status = job_store.get_status(job_id)
        if not job_status:
            logger.error(f"Job {job_id} not found")
            return False
        
        params = job_status.get("params", {})
        
        # Update status to RUNNING
        job_store.update_status(
            job_id,
            STATUS_RUNNING,
            progress={"completed_gen": 0, "total_gen": params.get("generations", 100)}
        )
        await event_bus.publish(
            job_id,
            "status",
            {
                "status": STATUS_RUNNING,
                "progress": {"completed_gen": 0, "total_gen": params.get("generations", 100)},
            },
        )
        
        # Get input data
        geojson = params.get("geojson")
        geojson_path = params.get("geojson_path")
        
        if geojson_path and not geojson:
            # Load from file
            import json
            try:
                with open(geojson_path) as f:
                    geojson = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load GeoJSON from {geojson_path}: {e}")
                job_store.update_status(job_id, STATUS_FAILED, error=f"Failed to load GeoJSON: {e}")
                return False
        
        if not geojson:
            job_store.update_status(job_id, STATUS_FAILED, error="No input data provided")
            return False
        
        # Parse parcels
        logger.info(f"Parsing parcels for job {job_id}")
        try:
            parcels = parse_parcels(geojson)
        except Exception as e:
            logger.error(f"Failed to parse parcels: {e}")
            job_store.update_status(job_id, STATUS_FAILED, error=f"Invalid input: {e}")
            return False
        
        if len(parcels) == 0:
            job_store.update_status(job_id, STATUS_FAILED, error="No valid parcels found")
            return False
        
        logger.info(f"Job {job_id}: {len(parcels)} parcels")
        
        # Create optimizer
        optimizer = LandUseOptimizer(
            parcels=parcels,
            population_size=params.get("population", 100),
            generations=params.get("generations", 100),
            mutation_rate=params.get("mutation_rate", 0.03),
            crossover_rate=params.get("crossover_rate", 0.9),
            crossover_type=params.get("crossover_type", "uniform"),
            seed=params.get("seed"),
            target_green_fraction=params.get("target_green_fraction", 0.3),
            strict_zoning=params.get("strict_zoning", False),
            n_jobs=params.get("n_jobs", 1)
        )
        
        # Define progress callback wrapper
        def on_progress(gen: int, total: int, info: Dict):
            job_store.update_status(
                job_id,
                STATUS_RUNNING,
                progress={
                    "completed_gen": gen,
                    "total_gen": total,
                    "best_risk": info.get("best_risk"),
                    "best_zoning": info.get("best_zoning")
                }
            )
            # Fire-and-forget publish (we're inside sync callback)
            try:
                loop = asyncio.get_event_loop()
                loop.create_task(
                    event_bus.publish(
                        job_id,
                        "progress",
                        {
                            "status": STATUS_RUNNING,
                            "progress": {
                                "completed_gen": gen,
                                "total_gen": total,
                                "best_risk": info.get("best_risk"),
                                "best_zoning": info.get("best_zoning"),
                                "elapsed_time": info.get("elapsed_time"),
                            },
                        },
                    )
                )
            except RuntimeError:
                # No running loop available
                pass
            
            if progress_callback:
                progress_callback(gen, total, info)
        
        # Run optimization
        logger.info(f"Job {job_id}: Starting optimization")
        start_time = time.time()
        
        plans = optimizer.optimize(progress_callback=on_progress)
        
        elapsed = time.time() - start_time
        logger.info(f"Job {job_id}: Optimization complete in {elapsed:.2f}s, {len(plans)} plans")
        
        # Select K diverse plans (default 8)
        k = params.get("plans_to_return", 8)
        selected_plans = optimizer.select_k_diverse(k)
        
        # Get summary
        summary = optimizer.get_summary()
        summary["elapsed_time_seconds"] = elapsed
        
        # Store results
        job_store.store_results(job_id, selected_plans, summary)
        
        # Mark as completed
        job_store.update_status(
            job_id,
            STATUS_COMPLETED,
            progress={
                "completed_gen": params.get("generations", 100),
                "total_gen": params.get("generations", 100),
                "elapsed_time": elapsed
            }
        )
        await event_bus.publish(
            job_id,
            "completed",
            {
                "status": STATUS_COMPLETED,
                "progress": {
                    "completed_gen": params.get("generations", 100),
                    "total_gen": params.get("generations", 100),
                    "elapsed_time": elapsed,
                },
            },
        )
        
        logger.info(f"Job {job_id} completed successfully")
        return True
        
    except Exception as e:
        logger.exception(f"Job {job_id} failed: {e}")
        job_store.update_status(job_id, STATUS_FAILED, error=str(e))
        try:
            await event_bus.publish(
                job_id,
                "failed",
                {"status": STATUS_FAILED, "error": str(e)},
            )
        except Exception:
            pass
        return False


class JobWorker:
    """Async job worker for processing optimization jobs.
    
    Can be used with asyncio for concurrent job processing.
    """
    
    def __init__(self, job_store: JobStore, max_concurrent: int = 2):
        self.job_store = job_store
        self.max_concurrent = max_concurrent
        self._running: set = set()
        self._semaphore = asyncio.Semaphore(max_concurrent)
    
    async def submit(self, job_id: str) -> asyncio.Task:
        """Submit a job for execution.
        
        Args:
            job_id: Job UUID
            
        Returns:
            asyncio.Task for the job
        """
        async with self._semaphore:
            self._running.add(job_id)
            try:
                success = await run_job(job_id, self.job_store)
                return success
            finally:
                self._running.discard(job_id)
    
    def is_running(self, job_id: str) -> bool:
        """Check if job is currently running."""
        return job_id in self._running
    
    @property
    def running_count(self) -> int:
        """Number of currently running jobs."""
        return len(self._running)


# Global worker instance
_worker: Optional[JobWorker] = None


def get_worker(job_store: Optional[JobStore] = None, max_concurrent: int = 2) -> JobWorker:
    """Get or create singleton JobWorker instance."""
    global _worker
    if _worker is None:
        if job_store is None:
            from spatial.job_store import get_job_store
            job_store = get_job_store()
        _worker = JobWorker(job_store, max_concurrent)
    return _worker


def run_job_sync(
    job_id: str,
    job_store: Optional[JobStore] = None,
    progress_callback: Optional[Callable[[int, int, Dict], None]] = None
) -> bool:
    """Synchronous wrapper for running a job.
    
    Useful for CLI scripts or testing.
    
    Args:
        job_id: Job UUID
        job_store: Optional JobStore (uses singleton if not provided)
        progress_callback: Progress callback
        
    Returns:
        True if successful
    """
    if job_store is None:
        from job_store import get_job_store
        job_store = get_job_store()
    
    # Run async function in event loop
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # We're in an async context, use run_coroutine_threadsafe
            future = asyncio.run_coroutine_threadsafe(
                run_job(job_id, job_store, progress_callback),
                loop
            )
            return future.result()
        else:
            return loop.run_until_complete(run_job(job_id, job_store, progress_callback))
    except RuntimeError:
        # No event loop, create one
        return asyncio.run(run_job(job_id, job_store, progress_callback))
