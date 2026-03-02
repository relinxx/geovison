"""In-process event bus for spatial job progress.

This module provides a lightweight pub/sub mechanism to stream job progress
updates (e.g., for WebSocket clients) without adding external dependencies.
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class JobEvent:
    job_id: str
    type: str
    payload: Dict[str, Any]


class SpatialEventBus:
    def __init__(self) -> None:
        self._queues: Dict[str, asyncio.Queue[JobEvent]] = {}
        self._lock = asyncio.Lock()

    async def get_queue(self, job_id: str) -> asyncio.Queue[JobEvent]:
        async with self._lock:
            q = self._queues.get(job_id)
            if q is None:
                q = asyncio.Queue(maxsize=200)
                self._queues[job_id] = q
            return q

    async def publish(self, job_id: str, event_type: str, payload: Dict[str, Any]) -> None:
        q = await self.get_queue(job_id)
        evt = JobEvent(job_id=job_id, type=event_type, payload=payload)

        try:
            q.put_nowait(evt)
        except asyncio.QueueFull:
            # Drop oldest to make room (avoid backpressure killing worker)
            try:
                _ = q.get_nowait()
            except asyncio.QueueEmpty:
                pass
            try:
                q.put_nowait(evt)
            except asyncio.QueueFull:
                logger.debug("Dropping event for job %s (queue full)", job_id)

    async def cleanup(self, job_id: str) -> None:
        async with self._lock:
            self._queues.pop(job_id, None)


_bus: Optional[SpatialEventBus] = None


def get_event_bus() -> SpatialEventBus:
    global _bus
    if _bus is None:
        _bus = SpatialEventBus()
    return _bus
