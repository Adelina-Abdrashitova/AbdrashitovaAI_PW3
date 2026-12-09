"""Retry: повторяет запрос при временном сбое."""

import asyncio


class Retry:
    def __init__(self, max_attempts: int = 2, delay_seconds: float = 0.5) -> None:
        self.max_attempts = max_attempts
        self.delay_seconds = delay_seconds

    async def call(self, coro_factory, retry_on: type[Exception]):
        for attempt in range(1, self.max_attempts + 1):
            try:
                return await coro_factory()
            except retry_on:
                if attempt == self.max_attempts:
                    raise
                if self.delay_seconds:
                    await asyncio.sleep(self.delay_seconds)
        raise RuntimeError("unreachable")  # pragma: no cover
