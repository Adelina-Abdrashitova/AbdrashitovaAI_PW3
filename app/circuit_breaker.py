"""Circuit Breaker: временно отключает вызовы к складу при серии сбоев."""

import asyncio
import time


class CircuitOpenError(Exception):
    """Выключатель разомкнут — вызов к складу не выполняется."""


class CircuitBreaker:
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(self, failure_threshold: int = 3, open_seconds: float = 15.0) -> None:
        self.failure_threshold = failure_threshold
        self.open_seconds = open_seconds
        self.state = self.CLOSED
        self.failure_count = 0
        self.opened_at = 0.0
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> "CircuitBreaker":
        async with self._lock:
            now = time.monotonic()
            if self.state == self.OPEN:
                if now - self.opened_at >= self.open_seconds:
                    # После паузы разрешаем один пробный вызов.
                    self.state = self.HALF_OPEN
                else:
                    raise CircuitOpenError("склад временно отключён (circuit breaker open)")
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False  # не подавляем исключения

    def record_success(self) -> None:
        self.state = self.CLOSED
        self.failure_count = 0

    def record_failure(self) -> None:
        if self.state == self.HALF_OPEN:
            # Пробный вызов не удался — снова размыкаем цепь.
            self.state = self.OPEN
            self.opened_at = time.monotonic()
            return
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.state = self.OPEN
            self.opened_at = time.monotonic()
