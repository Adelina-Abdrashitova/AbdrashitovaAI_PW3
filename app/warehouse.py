"""Клиент внешнего склада и шлюз, применяющий Bulkhead и Circuit Breaker."""

import httpx

from .bulkhead import Bulkhead
from .circuit_breaker import CircuitBreaker


class WarehouseUnavailableError(Exception):
    """Склад не смог ответить: 503, таймаут или сетевая ошибка."""


class WarehouseBadRequestError(Exception):
    """Склад вернул 400 — некорректный запрос."""


class Availability:
    """Результат проверки наличия."""

    def __init__(self, sku: str, quantity: int, available: bool, known: bool) -> None:
        self.sku = sku
        self.quantity = quantity
        self.available = available  # хватает ли запчастей (если known=True)
        self.known = known          # известен ли артикул складу


class WarehouseClient:
    """HTTP-клиент по контракту внешнего склада (warehouse.openapi.json)."""

    def __init__(self, base_url: str, connect_timeout: float, read_timeout: float) -> None:
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(
                connect=connect_timeout,
                read=read_timeout,
                write=connect_timeout,
                pool=connect_timeout,
            ),
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def check_availability(self, sku: str, quantity: int) -> Availability:
        try:
            resp = await self._client.get(
                f"/v1/parts/{sku}/availability", params={"quantity": quantity}
            )
        except httpx.TimeoutException:
            raise WarehouseUnavailableError("склад не ответил вовремя (timeout)")
        except httpx.RequestError as exc:
            raise WarehouseUnavailableError(f"сетевая ошибка: {exc}")

        if resp.status_code == 200:
            data = resp.json()
            return Availability(sku, quantity, available=bool(data.get("available")), known=True)
        if resp.status_code == 404:
            return Availability(sku, quantity, available=False, known=False)
        if resp.status_code == 400:
            raise WarehouseBadRequestError("склад считает запрос некорректным")
        if resp.status_code == 503:
            raise WarehouseUnavailableError("склад временно недоступен")
        raise WarehouseUnavailableError(f"неожиданный ответ склада: {resp.status_code}")


class WarehouseGateway:
    """Обёртка над клиентом склада: Bulkhead + Circuit Breaker + Retry."""

    def __init__(self, client: WarehouseClient, bulkhead: Bulkhead, breaker: CircuitBreaker, retry) -> None:
        self._client = client
        self._bulkhead = bulkhead
        self._breaker = breaker
        self._retry = retry

    async def check_availability(self, sku: str, quantity: int) -> Availability:
        async with self._bulkhead:      # 1. Bulkhead: занимаем слот
            async with self._breaker:   # 2. Circuit Breaker: пропускаем вызов?
                try:
                    result = await self._retry.call(  # 3. Retry: повтор при сбое
                        lambda: self._client.check_availability(sku, quantity),
                        retry_on=WarehouseUnavailableError,
                    )
                except WarehouseUnavailableError:
                    self._breaker.record_failure()
                    raise
                self._breaker.record_success()
                return result
