"""Job persistence layer for land-use optimization.

Manages job lifecycle with SQLite for metadata and filesystem for GeoJSON outputs.
"""

import hashlib
import json
import logging
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from spatial.optimizer import Plan

logger = logging.getLogger(__name__)

# Job status constants
STATUS_QUEUED = "QUEUED"
STATUS_RUNNING = "RUNNING"
STATUS_COMPLETED = "COMPLETED"
STATUS_FAILED = "FAILED"

# Default paths
DEFAULT_DB_PATH = Path(__file__).parent.parent / "outputs" / "spatial_jobs.db"
DEFAULT_OUTPUT_DIR = Path(__file__).parent.parent / "outputs" / "spatial"


class JobStore:
    """Manages job persistence with SQLite and filesystem storage.
    
    Database schema:
    - jobs: id, status, params, progress, created_at, started_at, completed_at, error, output_dir
    """
    
    def __init__(
        self,
        db_path: Optional[Path] = None,
        output_dir: Optional[Path] = None
    ):
        self.db_path = db_path or DEFAULT_DB_PATH
        self.output_dir = output_dir or DEFAULT_OUTPUT_DIR
        
        # Ensure directories exist
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize database
        self._init_db()
    
    def _init_db(self) -> None:
        """Create database tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL CHECK(status IN ('QUEUED', 'RUNNING', 'COMPLETED', 'FAILED')),
                    params TEXT NOT NULL,
                    progress TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    started_at TIMESTAMP,
                    completed_at TIMESTAMP,
                    error TEXT,
                    output_dir TEXT
                )
            """)
            
            # Create index for status queries
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)
            """)
            
            conn.commit()
        
        logger.info(f"Job store initialized: {self.db_path}")
    
    def create_job(
        self,
        params: Dict[str, Any],
        use_cache: bool = True
    ) -> str:
        """Create a new job.
        
        If use_cache is True and an identical job exists and is completed,
        returns the existing job_id.
        
        Args:
            params: Job parameters dict
            use_cache: Whether to check for cached results
            
        Returns:
            job_id (UUID string)
        """
        # Compute cache key if requested
        cache_key = None
        if use_cache:
            cache_key = self._compute_cache_key(params)
            existing = self._find_completed_job_by_hash(cache_key)
            if existing:
                # Guard against stale DB rows where outputs have been deleted.
                meta_path = self.output_dir / existing / "job_meta.json"
                if meta_path.exists():
                    logger.info(f"Cache hit: returning existing job {existing}")
                    return existing
                logger.warning(
                    f"Cache hit job {existing} is missing results on disk ({meta_path}); treating as cache miss"
                )
        
        job_id = str(uuid4())
        
        # Add cache key to params for future lookups
        params_with_cache = params.copy()
        if cache_key:
            params_with_cache["cache_key"] = cache_key
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO jobs (id, status, params, progress, output_dir)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    STATUS_QUEUED,
                    json.dumps(params_with_cache),
                    json.dumps({"completed_gen": 0, "total_gen": params.get("generations", 50)}),
                    str(self.output_dir / job_id)
                )
            )
            conn.commit()
        
        # Create output directory
        job_output_dir = self.output_dir / job_id
        job_output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Created job {job_id}")
        return job_id
    
    def _compute_cache_key(self, params: Dict[str, Any]) -> str:
        """Compute deterministic hash of parameters for caching."""
        # Extract key fields for cache key
        key_data = {
            "parcels_hash": self._hash_parcels(params.get("geojson")),
            "population": params.get("population", 100),
            "generations": params.get("generations", 100),
            "mutation_rate": params.get("mutation_rate", 0.03),
            "crossover_rate": params.get("crossover_rate", 0.9),
            "seed": params.get("seed"),
            "target_green_fraction": params.get("target_green_fraction", 0.3),
            "strict_zoning": params.get("strict_zoning", False)
        }
        
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _hash_parcels(self, geojson: Optional[Dict]) -> str:
        """Compute hash of parcel data."""
        if not geojson:
            return "no_parcels"
        
        # Extract parcel IDs and compute hash
        features = geojson.get("features", [])
        ids = []
        for f in features:
            props = f.get("properties", {})
            pid = props.get("id") or props.get("parcel_id") or props.get("apn") or ""
            ids.append(pid)
        
        ids_str = json.dumps(sorted(ids))
        return hashlib.md5(ids_str.encode()).hexdigest()[:16]
    
    def _find_completed_job_by_hash(self, cache_key: str) -> Optional[str]:
        """Find a completed job matching the cache key."""
        # Store cache key in params, query for it
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT id FROM jobs
                WHERE status = ? AND json_extract(params, '$.cache_key') = ?
                ORDER BY completed_at DESC
                LIMIT 1
                """,
                (STATUS_COMPLETED, cache_key)
            )
            row = cursor.fetchone()
            if row:
                return row[0]
        return None
    
    def update_status(
        self,
        job_id: str,
        status: str,
        progress: Optional[Dict] = None,
        error: Optional[str] = None
    ) -> None:
        """Update job status and progress.
        
        Args:
            job_id: Job UUID
            status: New status
            progress: Optional progress dict (e.g., {"completed_gen": 10, "total_gen": 100})
            error: Optional error message (for FAILED status)
        """
        now = datetime.utcnow().isoformat()
        
        with sqlite3.connect(self.db_path) as conn:
            if status == STATUS_RUNNING:
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = ?, progress = ?, started_at = ?
                    WHERE id = ?
                    """,
                    (status, json.dumps(progress) if progress else None, now, job_id)
                )
            elif status in (STATUS_COMPLETED, STATUS_FAILED):
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = ?, progress = ?, completed_at = ?, error = ?
                    WHERE id = ?
                    """,
                    (status, json.dumps(progress) if progress else None, now, error, job_id)
                )
            else:
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = ?, progress = ?
                    WHERE id = ?
                    """,
                    (status, json.dumps(progress) if progress else None, job_id)
                )
            conn.commit()
        
        logger.debug(f"Updated job {job_id} status: {status}")
    
    def store_results(
        self,
        job_id: str,
        plans: List[Plan],
        summary: Dict[str, Any]
    ) -> None:
        """Store optimization results.
        
        Writes:
        - job_meta.json: Full job metadata
        - plan_{i}.geojson: Each plan GeoJSON
        - summary.json: KPIs summary
        
        Args:
            job_id: Job UUID
            plans: List of Plan objects
            summary: Optimization summary
        """
        job_dir = self.output_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        
        # Get job params
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT params, created_at FROM jobs WHERE id = ?",
                (job_id,)
            )
            row = cursor.fetchone()
            params = json.loads(row[0]) if row else {}
            created_at = row[1] if row else None
        
        # Build metadata
        metadata = {
            "job_id": job_id,
            "status": STATUS_COMPLETED,
            "created_at": created_at,
            "completed_at": datetime.utcnow().isoformat(),
            "params": params,
            "summary": summary,
            "plans": [
                {
                    "plan_id": p.plan_id,
                    "kpis": p.kpis,
                    "rank": p.rank,
                    "crowding_distance": p.crowding_distance,
                    "filename": f"plan_{i}.geojson"
                }
                for i, p in enumerate(plans)
            ]
        }
        
        # Write metadata
        with open(job_dir / "job_meta.json", "w") as f:
            json.dump(metadata, f, indent=2)
        
        # Write each plan
        for i, plan in enumerate(plans):
            geojson = plan.to_geojson()
            with open(job_dir / f"plan_{i}.geojson", "w") as f:
                json.dump(geojson, f, indent=2)
        
        # Write summary
        with open(job_dir / "summary.json", "w") as f:
            json.dump({
                "job_id": job_id,
                "num_plans": len(plans),
                "objectives": summary.get("objectives", {}),
                "plans_kpis": [p.kpis for p in plans]
            }, f, indent=2)
        
        logger.info(f"Stored {len(plans)} plans for job {job_id}")
    
    def get_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job status and metadata.
        
        Returns:
            Dict with job info or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT id, status, params, progress, created_at, started_at, completed_at, error
                FROM jobs
                WHERE id = ?
                """,
                (job_id,)
            )
            row = cursor.fetchone()
            
            if not row:
                return None
            
            return {
                "job_id": row[0],
                "status": row[1],
                "params": json.loads(row[2]) if row[2] else {},
                "progress": json.loads(row[3]) if row[3] else {},
                "created_at": row[4],
                "started_at": row[5],
                "completed_at": row[6],
                "error": row[7]
            }
    
    def get_result(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job results (for COMPLETED jobs).
        
        Returns:
            Dict with result info or None
        """
        status = self.get_status(job_id)
        if not status:
            return None
        
        if status["status"] != STATUS_COMPLETED:
            return {
                "job_id": job_id,
                "status": status["status"],
                "error": status.get("error"),
                "message": f"Job is {status['status']}, not COMPLETED"
            }
        
        # Load metadata
        job_dir = self.output_dir / job_id
        meta_path = job_dir / "job_meta.json"
        
        if not meta_path.exists():
            return {
                "job_id": job_id,
                "status": "ERROR",
                "error": "Results not found on disk"
            }
        
        with open(meta_path) as f:
            metadata = json.load(f)
        
        # Build response with download URLs
        result = {
            "job_id": job_id,
            "status": STATUS_COMPLETED,
            "params": metadata.get("params", {}),
            "summary": metadata.get("summary", {}),
            "plans": [
                {
                    "plan_id": p["plan_id"],
                    "kpis": p["kpis"],
                    "download_url": f"/spatial/geojson/{job_id}/{p['plan_id']}"
                }
                for p in metadata.get("plans", [])
            ],
            "download_base_url": f"/spatial/geojson/{job_id}"
        }
        
        return result
    
    def get_plan_geojson(self, job_id: str, plan_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific plan's GeoJSON.
        
        Args:
            job_id: Job UUID
            plan_id: Plan ID (e.g., "plan_0")
            
        Returns:
            GeoJSON dict or None
        """
        # Validate job exists and is completed
        status = self.get_status(job_id)
        if not status:
            return None
        
        if status["status"] != STATUS_COMPLETED:
            return None
        
        # Extract plan index from plan_id
        try:
            plan_idx = int(plan_id.replace("plan_", ""))
        except ValueError:
            return None
        
        # Load plan file
        job_dir = self.output_dir / job_id
        plan_path = job_dir / f"plan_{plan_idx}.geojson"
        
        if not plan_path.exists():
            return None
        
        with open(plan_path) as f:
            return json.load(f)
    
    def list_jobs(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """List jobs with optional filtering.
        
        Args:
            status: Filter by status
            limit: Max results
            offset: Pagination offset
            
        Returns:
            List of job dicts
        """
        with sqlite3.connect(self.db_path) as conn:
            if status:
                cursor = conn.execute(
                    """
                    SELECT id, status, params, created_at, completed_at
                    FROM jobs
                    WHERE status = ?
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (status, limit, offset)
                )
            else:
                cursor = conn.execute(
                    """
                    SELECT id, status, params, created_at, completed_at
                    FROM jobs
                    ORDER BY created_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    (limit, offset)
                )
            
            rows = cursor.fetchall()
            
            return [
                {
                    "job_id": row[0],
                    "status": row[1],
                    "params": json.loads(row[2]) if row[2] else {},
                    "created_at": row[3],
                    "completed_at": row[4]
                }
                for row in rows
            ]
    
    def cleanup_old_jobs(self, max_age_hours: int = 24) -> int:
        """Clean up old completed/failed jobs.
        
        Args:
            max_age_hours: Delete jobs older than this
            
        Returns:
            Number of jobs deleted
        """
        cutoff = time.time() - (max_age_hours * 3600)
        cutoff_iso = datetime.utcfromtimestamp(cutoff).isoformat()
        
        with sqlite3.connect(self.db_path) as conn:
            # Get old job IDs
            cursor = conn.execute(
                """
                SELECT id FROM jobs
                WHERE status IN (?, ?)
                AND completed_at < ?
                """,
                (STATUS_COMPLETED, STATUS_FAILED, cutoff_iso)
            )
            job_ids = [row[0] for row in cursor.fetchall()]
            
            # Delete from database
            conn.execute(
                """
                DELETE FROM jobs
                WHERE status IN (?, ?)
                AND completed_at < ?
                """,
                (STATUS_COMPLETED, STATUS_FAILED, cutoff_iso)
            )
            conn.commit()
        
        # Delete output directories
        for job_id in job_ids:
            job_dir = self.output_dir / job_id
            if job_dir.exists():
                import shutil
                shutil.rmtree(job_dir)
        
        logger.info(f"Cleaned up {len(job_ids)} old jobs")
        return len(job_ids)


# Singleton instance
_job_store: Optional[JobStore] = None


def get_job_store() -> JobStore:
    """Get or create singleton JobStore instance."""
    global _job_store
    if _job_store is None:
        _job_store = JobStore()
    return _job_store
