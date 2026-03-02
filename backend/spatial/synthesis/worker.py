from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from spatial.job_store import DEFAULT_OUTPUT_DIR
from spatial.synthesis.cache import LayoutCache
from spatial.synthesis.engine import SpatialSynthesisEngine
from spatial.synthesis.jobs import LayoutJobStatus, get_layout_job_store
from spatial.synthesis.events import get_layout_event_bus
from spatial.synthesis.storage import layout_dir

logger = logging.getLogger(__name__)


class LayoutWorker:
    def __init__(self, max_concurrent: int = 2) -> None:
        self.max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)

    async def submit(self, layout_job_id: str) -> bool:
        async with self._semaphore:
            return await self._run(layout_job_id)

    async def _run(self, layout_job_id: str) -> bool:
        bus = get_layout_event_bus()
        store = get_layout_job_store()
        job = store.get(layout_job_id)
        if not job:
            return False

        loop = asyncio.get_running_loop()

        job_id = job["job_id"]
        plan_id = job["plan_id"]
        params: Dict[str, Any] = job.get("params", {})

        base_output_dir = Path(DEFAULT_OUTPUT_DIR)
        cache = LayoutCache(base_output_dir)
        engine = SpatialSynthesisEngine(cache=cache)
        out_dir = str(layout_dir(base_output_dir, job_id, plan_id))

        try:
            store.update(
                layout_job_id,
                LayoutJobStatus.RUNNING,
                progress={"stage": "roads", "percent": 0},
                output_path=out_dir,
            )

            await bus.publish(
                layout_job_id,
                "progress",
                {"stage": "roads", "percent": 0},
            )

            def on_progress(stage: str, percent: int) -> None:
                # Best-effort: publish progress from possibly non-event-loop thread.
                try:
                    payload = {"stage": stage, "percent": int(percent)}

                    def _publish() -> None:
                        asyncio.create_task(bus.publish(layout_job_id, "progress", payload))

                    loop.call_soon_threadsafe(_publish)
                except Exception:
                    pass
                try:
                    store.update(layout_job_id, LayoutJobStatus.RUNNING, progress={"stage": stage, "percent": int(percent)})
                except Exception:
                    pass

            layout = await asyncio.to_thread(
                engine.generate_layout,
                job_id=job_id,
                plan_id=plan_id,
                layout_job_id=layout_job_id,
                params=params,
                progress_callback=on_progress,
            )

            # Persist to disk
            cache.store(job_id, plan_id, layout)

            store.update(layout_job_id, LayoutJobStatus.COMPLETED, progress={"stage": "networks", "percent": 100}, output_path=out_dir)
            await bus.publish(layout_job_id, "completed", {"stage": "networks", "percent": 100})
            return True
        except Exception as e:
            logger.exception("Layout job %s failed: %s", layout_job_id, e)
            store.update(layout_job_id, LayoutJobStatus.FAILED, error=str(e), progress={"stage": "failed", "percent": 100}, output_path=out_dir)
            try:
                await bus.publish(layout_job_id, "failed", {"stage": "failed", "percent": 100, "error": str(e)})
            except Exception:
                pass
            return False


_worker: Optional[LayoutWorker] = None


def get_layout_worker(max_concurrent: int = 2) -> LayoutWorker:
    global _worker
    if _worker is None:
        _worker = LayoutWorker(max_concurrent=max_concurrent)
    return _worker
