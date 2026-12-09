"""Bulkhead: ограничивает число одновременных вызовов к складу."""

import asyncio


class Bulkhead:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._semaphore = asyncio.Semaphore(limit)

    async def __aenter__(self) -> "Bulkhead":
        await self._semaphore.acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        self._semaphore.release()
        return False
