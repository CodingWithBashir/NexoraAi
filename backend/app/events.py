"""Tiny in-process pub/sub used to fan task and notification updates out to SSE clients."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._subs: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    def publish(self, channel: str, event: str, data: Any) -> None:
        msg = {"event": event, "data": data}
        for q in list(self._subs.get(channel, ())) + list(self._subs.get("*", ())):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:  # slow consumer: drop rather than block the agent
                pass

    def open(self, channel: str) -> asyncio.Queue[dict[str, Any]]:
        """Register a subscriber queue. Always pair with :meth:`close` (use try/finally)."""
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=1000)
        self._subs[channel].add(q)
        return q

    def close(self, channel: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subs[channel].discard(q)

    def subscribers(self, channel: str) -> int:
        return len(self._subs.get(channel, ()))


def sse(event: str, data: Any) -> str:
    """Format one Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


bus = EventBus()
