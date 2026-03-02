from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4

from spatial.job_store import DEFAULT_DB_PATH, DEFAULT_OUTPUT_DIR

logger = logging.getLogger(__name__)


class LayoutJobStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass
class LayoutJob:
    id: str
    job_id: str
    plan_id: str
    status: str
    params: Dict[str, Any]
    progress: Dict[str, Any]
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]
    error: Optional[str]


class LayoutJobStore:
    def __init__(
        self,
        db_path: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ) -> None:
        self.db_path = db_path or DEFAULT_DB_PATH
        self.output_dir = output_dir or DEFAULT_OUTPUT_DIR
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS layout_jobs (
                    id TEXT PRIMARY KEY,
                    parent_job_id TEXT,
                    job_id TEXT NOT NULL,
                    plan_id TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('QUEUED','RUNNING','COMPLETED','FAILED')),
                    params TEXT NOT NULL,
                    progress TEXT,
                    seed INTEGER,
                    output_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    started_at TIMESTAMP,
                    completed_at TIMESTAMP,
                    error TEXT
                )
                """
            )

            # Best-effort migration for older installs (SQLite is permissive here)
            cur = conn.execute("PRAGMA table_info(layout_jobs)")
            cols = {r[1] for r in cur.fetchall()}
            if "parent_job_id" not in cols:
                conn.execute("ALTER TABLE layout_jobs ADD COLUMN parent_job_id TEXT")
            if "seed" not in cols:
                conn.execute("ALTER TABLE layout_jobs ADD COLUMN seed INTEGER")
            if "output_path" not in cols:
                conn.execute("ALTER TABLE layout_jobs ADD COLUMN output_path TEXT")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_layout_jobs_status ON layout_jobs(status)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_layout_jobs_job_plan ON layout_jobs(job_id, plan_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_layout_jobs_parent_plan ON layout_jobs(parent_job_id, plan_id)"
            )
            conn.commit()

    def create_job(self, job_id: str, plan_id: str, params: Dict[str, Any]) -> str:
        layout_job_id = str(uuid4())
        with sqlite3.connect(self.db_path) as conn:
            seed = params.get("seed") if isinstance(params, dict) else None
            conn.execute(
                """
                INSERT INTO layout_jobs (id, parent_job_id, job_id, plan_id, status, params, progress, seed, output_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    layout_job_id,
                    job_id,
                    job_id,
                    plan_id,
                    LayoutJobStatus.QUEUED.value,
                    json.dumps(params),
                    json.dumps({"step": "queued"}),
                    seed,
                    None,
                ),
            )
            conn.commit()
        return layout_job_id

    def get(self, layout_job_id: str) -> Optional[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """
                SELECT id, parent_job_id, job_id, plan_id, status, params, progress, seed, output_path, created_at, started_at, completed_at, error
                FROM layout_jobs
                WHERE id = ?
                """,
                (layout_job_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "layout_job_id": row[0],
                "parent_job_id": row[1] or row[2],
                "job_id": row[2],
                "plan_id": row[3],
                "status": row[4],
                "params": json.loads(row[5]) if row[5] else {},
                "progress": json.loads(row[6]) if row[6] else {},
                "seed": row[7],
                "output_path": row[8],
                "created_at": row[9],
                "started_at": row[10],
                "completed_at": row[11],
                "error": row[12],
            }

    def update(
        self,
        layout_job_id: str,
        status: LayoutJobStatus,
        progress: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        output_path: Optional[str] = None,
    ) -> None:
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            if status == LayoutJobStatus.RUNNING:
                conn.execute(
                    """
                    UPDATE layout_jobs
                    SET status = ?, progress = ?, started_at = ?, output_path = COALESCE(?, output_path)
                    WHERE id = ?
                    """,
                    (status.value, json.dumps(progress or {}), now, output_path, layout_job_id),
                )
            elif status in (LayoutJobStatus.COMPLETED, LayoutJobStatus.FAILED):
                conn.execute(
                    """
                    UPDATE layout_jobs
                    SET status = ?, progress = ?, completed_at = ?, error = ?, output_path = COALESCE(?, output_path)
                    WHERE id = ?
                    """,
                    (status.value, json.dumps(progress or {}), now, error, output_path, layout_job_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE layout_jobs
                    SET status = ?, progress = ?, output_path = COALESCE(?, output_path)
                    WHERE id = ?
                    """,
                    (status.value, json.dumps(progress or {}), output_path, layout_job_id),
                )
            conn.commit()


_layout_job_store: Optional[LayoutJobStore] = None


def get_layout_job_store() -> LayoutJobStore:
    global _layout_job_store
    if _layout_job_store is None:
        _layout_job_store = LayoutJobStore()
    return _layout_job_store
