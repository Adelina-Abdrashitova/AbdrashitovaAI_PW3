"""Сервис заявок: проверка наличия запчастей и просмотр заявки по номеру."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .bulkhead import Bulkhead
from .circuit_breaker import CircuitBreaker, CircuitOpenError
from .config import settings
from .retry import Retry
from .store import next_number, orders
from .warehouse import (
    WarehouseBadRequestError,
    WarehouseClient,
    WarehouseGateway,
    WarehouseUnavailableError,
)

app = FastAPI(title="Сервис заявок")

client = WarehouseClient(settings.warehouse_base_url, settings.connect_timeout, settings.read_timeout)
breaker = CircuitBreaker(settings.circuit_failure_threshold, settings.circuit_open_seconds)
bulkhead = Bulkhead(settings.bulkhead_limit)
retry = Retry(settings.retry_max_attempts, settings.retry_delay_seconds)
gateway = WarehouseGateway(client, bulkhead, breaker, retry)


class OrderRequest(BaseModel):
    sku: str
    quantity: int


def _order(number: str, sku: str, quantity: int, availability: str, message: str) -> dict:
    return {
        "order_number": number,
        "sku": sku,
        "quantity": quantity,
        "availability": availability,
        "message": message,
    }


@app.post("/v1/orders")
async def create_order(req: OrderRequest) -> dict:
    """Проверка наличия: создаём заявку и спрашиваем склад о запчастях."""
    if req.quantity <= 0:
        raise HTTPException(status_code=400, detail="количество должно быть больше нуля")

    try:
        avail = await gateway.check_availability(req.sku, req.quantity)
    except CircuitOpenError:
        raise HTTPException(
            status_code=503,
            detail="склад временно отключён (circuit breaker), наличие неизвестно",
        )
    except WarehouseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"наличие неизвестно: {exc}")
    except WarehouseBadRequestError:
        raise HTTPException(status_code=400, detail="склад считает запрос некорректным")

    if not avail.known:
        raise HTTPException(status_code=404, detail=f"артикул {req.sku} не найден")

    availability = "available" if avail.available else "unavailable"
    message = "запчастей достаточно" if avail.available else "запчастей не хватает"
    order = _order(next_number(), req.sku, req.quantity, availability, message)
    orders[order["order_number"]] = order
    return order


@app.get("/v1/orders/{number}")
async def get_order(number: str) -> dict:
    """Просмотр заявки по номеру — не зависит от склада."""
    order = orders.get(number)
    if order is None:
        raise HTTPException(status_code=404, detail="заявка не найдена")
    return order
