# Сервис заявок (практическая работа №3)

Защита сервиса заявок от медленного и нестабильного склада. Реализованы две операции:

- **Проверка наличия запчастей** — `POST /v1/orders` создаёт заявку по артикулу и количеству и спрашивает внешний склад.
- **Просмотр заявки по номеру** — `GET /v1/orders/{number}` читает заявку из памяти и не зависит от склада.

## Реализованные паттерны

| Паттерн | Где в коде | Что делает |
|---|---|---|
| **Timeout** | `app/warehouse.py` (`httpx.Timeout`), настройки в `app/config.py` | Ограничивает ожидание ответа склада |
| **Circuit Breaker** | `app/circuit_breaker.py` | При серии сбоев временно отключает вызовы к складу, затем пробный вызов |
| **Retry** | `app/retry.py` | Повторяет вызов к складу при временном сбое (503/таймаут) |
| **Bulkhead** | `app/bulkhead.py` | Ограничивает число одновременных вызовов к складу (`asyncio.Semaphore`) |
| **Fallback** | `app/main.py` | При 503/таймауте/отключении возвращает `503` с пояснением «наличие неизвестно» |

## Запуск

### Вариант 1 — Docker (склад + сервис вместе)

```bash
docker compose up --build
```

Сервис: http://localhost:8000 · Mock-склад: http://localhost:9000

### Вариант 2 — локально

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# в одном терминале — mock-склад
uvicorn mock_warehouse:app --port 9000

# в другом — сервис заявок
uvicorn app.main:app --port 8000
```

## Примеры запросов

```bash
# есть в наличии (P-42, stock=10)
curl -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -d "{\"sku\":\"P-42\",\"quantity\":3}"

# не хватает
curl -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -d "{\"sku\":\"P-42\",\"quantity\":50}"

# неизвестный артикул -> 404
curl -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -d "{\"sku\":\"X-1\",\"quantity\":1}"

# просмотр заготовленной заявки
curl http://localhost:8000/v1/orders/ORD-1001
```

## Коды ответа сервиса

| Ответ склада | Код сервиса | Результат |
|---|---|---|
| `200` available=true | `200` | `availability="available"` |
| `200` available=false | `200` | `availability="unavailable"` |
| `400` | `400` | некорректный запрос |
| `404` | `404` | неизвестный артикул |
| `503` / таймаут / нет ответа | `503` | наличие неизвестно |

## Проверка сценариев сбоя

Состояние mock-склада меняется на лету (без перезапуска) через `PUT /mock/state`:

```bash
# склад отвечает медленно (таймаут)
curl -X PUT http://localhost:9000/mock/state -H "Content-Type: application/json" -d "{\"delay\": 5}"

# склад недоступен (503)
curl -X PUT http://localhost:9000/mock/state -H "Content-Type: application/json" -d "{\"unavailable\": true}"

# вернуть в норму
curl -X PUT http://localhost:9000/mock/state -H "Content-Type: application/json" -d "{\"delay\": 0, \"unavailable\": false}"

# посмотреть текущее состояние
curl http://localhost:9000/mock/state
```

При `unavailable=true` после трёх ошибок срабатывает Circuit Breaker — сервис сразу возвращает `503`, не ожидая склад.

Начальное состояние можно задать переменными окружения `MOCK_DELAY` и `MOCK_UNAVAILABLE` (см. `docker-compose.yml`).

## Настройки клиента склада (переменные окружения)

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `WAREHOUSE_BASE_URL` | `http://localhost:9000` | Базовый адрес склада |
| `WAREHOUSE_CONNECT_TIMEOUT` | `0.5` | Таймаут соединения, с |
| `WAREHOUSE_READ_TIMEOUT` | `2.0` | Таймаут чтения ответа, с |
| `CIRCUIT_FAILURE_THRESHOLD` | `3` | Число ошибок до размыкания |
| `CIRCUIT_OPEN_SECONDS` | `15.0` | Пауза до пробного вызова, с |
| `BULKHEAD_LIMIT` | `5` | Максимум одновременных вызовов к складу |
| `RETRY_MAX_ATTEMPTS` | `2` | Максимум попыток вызова склада |
| `RETRY_DELAY_SECONDS` | `0.5` | Пауза между попытками, с |
