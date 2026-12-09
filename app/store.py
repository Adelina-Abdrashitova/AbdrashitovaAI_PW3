"""Хранилище заявок в памяти."""

import itertools

# Заранее подготовленная заявка — диспетчер может открыть её по номеру,
# пока другие пользователи ждут ответа склада.
orders = {
    "ORD-1001": {
        "order_number": "ORD-1001",
        "sku": "P-42",
        "quantity": 3,
        "availability": "unknown",
        "message": "заявка создана, наличие ещё не проверялось",
    }
}

_counter = itertools.count(1002)


def next_number() -> str:
    return f"ORD-{next(_counter)}"
