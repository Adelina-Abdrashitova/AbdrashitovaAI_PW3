"""Mock-склад для локальной проверки сценариев (не входит в задание).

Состояние склада меняется на лету через PUT /mock/state:
  {"delay": 5.0}          — склад отвечает с задержкой (имитация медленного склада)
  {"unavailable": true}   — склад всегда отвечает 503 (временно недоступен)

Начальное состояние можно задать переменными окружения MOCK_DELAY и MOCK_UNAVAILABLE.
"""

import asyncio
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Mock Склад")

STOCK = {"P-42": 10}

# Текущее состояние склада.
state = {
    "delay": float(os.getenv("MOCK_DELAY", "0")),
    "unavailable": os.getenv("MOCK_UNAVAILABLE") == "1",
}


class MockState(BaseModel):
    delay: float | None = None        # задержка ответа в секундах (0 — без задержки)
    unavailable: bool | None = None   # True — склад всегда отвечает 503


@app.get("/mock/state")
async def get_state():
    return dict(state)


@app.put("/mock/state")
async def set_state(update: MockState):
    data = update.model_dump(exclude_unset=True)
    if "delay" in data and data["delay"] is not None:
        if data["delay"] < 0:
            raise HTTPException(status_code=400, detail="задержка не может быть отрицательной")
        state["delay"] = float(data["delay"])
    if "unavailable" in data and data["unavailable"] is not None:
        state["unavailable"] = bool(data["unavailable"])
    return dict(state)


@app.get("/v1/parts/{sku}/availability")
async def availability(sku: str, quantity: int = 0):
    if state["delay"]:
        await asyncio.sleep(state["delay"])

    if state["unavailable"]:
        raise HTTPException(status_code=503, detail="склад временно недоступен")

    if quantity <= 0:
        raise HTTPException(status_code=400, detail="некорректное количество")

    if sku not in STOCK:
        raise HTTPException(status_code=404, detail="артикул не найден")

    return {"sku": sku, "quantity": quantity, "available": quantity <= STOCK[sku]}
