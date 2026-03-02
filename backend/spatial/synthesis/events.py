from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class LayoutJobEvent:
    type: str
    layout_job_id: str
    payload: Dict[str, Any]


class LayoutEventBus:
    """In-process pub/sub bus for layout job events.

    Kept separate from the Spatial Agent event bus to preserve separation of concerns.
    """

    def __init__(self) -> None:
        self._queues: Dict[str, asyncio.Queue[LayoutJobEvent]] = {}
        self._lock = asyncio.Lock()

    async def get_queue(self, layout_job_id: str) -> asyncio.Queue[LayoutJobEvent]:
        async with self._lock:
            q = self._queues.get(layout_job_id)
            if q is None:
                q = asyncio.Queue()
                self._queues[layout_job_id] = q
            return q

    async def publish(self, layout_job_id: str, type: str, payload: Optional[Dict[str, Any]] = None) -> None:
        q = await self.get_queue(layout_job_id)
        await q.put(LayoutJobEvent(type=type, layout_job_id=layout_job_id, payload=payload or {}))


_layout_bus: Optional[LayoutEventBus] = None


def get_layout_event_bus() -> LayoutEventBus:
    global _layout_bus
    if _layout_bus is None:
        _layout_bus = LayoutEventBus()
    return _layout_bus
