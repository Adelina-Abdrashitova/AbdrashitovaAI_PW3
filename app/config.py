"""Настройки сервиса заявок. Читаются из переменных окружения."""

import os


def _get_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw is not None else default


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw is not None else default


class Settings:
    def __init__(self) -> None:
        # Базовый адрес внешнего склада (вынесен в настройки клиента).
        self.warehouse_base_url = os.getenv("WAREHOUSE_BASE_URL", "http://localhost:9000")

        # Timeout: сколько готовы ждать ответа склада.
        self.connect_timeout = _get_float("WAREHOUSE_CONNECT_TIMEOUT", 0.5)
        self.read_timeout = _get_float("WAREHOUSE_READ_TIMEOUT", 2.0)

        # Circuit Breaker.
        self.circuit_failure_threshold = _get_int("CIRCUIT_FAILURE_THRESHOLD", 3)
        self.circuit_open_seconds = _get_float("CIRCUIT_OPEN_SECONDS", 15.0)

        # Bulkhead.
        self.bulkhead_limit = _get_int("BULKHEAD_LIMIT", 5)

        # Retry.
        self.retry_max_attempts = _get_int("RETRY_MAX_ATTEMPTS", 2)
        self.retry_delay_seconds = _get_float("RETRY_DELAY_SECONDS", 0.5)


settings = Settings()
