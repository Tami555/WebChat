# Тесты

Запуск (из корня проекта): `pytest tests` или отдельно `pytest tests/unit`, `pytest tests/ws`, `pytest tests/e2e`.

Нужно: файл `.env.test`, БД и Redis для тестов, `asyncio_mode = "auto"` в настройках pytest
(async-фикстуры и тесты без `@pytest.mark.asyncio`).

## Структура

| Папка | Что проверяет | Нужны БД/Redis |
|---|---|---|
| `unit/` | чистая логика: схемы, проверки путей, файловые сервисы, `LocalFileManager`, ws-кадры, роутер и диспетчер | нет |
| `ws/` | ws-команды целиком (диспетчер → сервисы → БД → рассылка) на поддельных сокетах | да |
| `e2e/` | http-эндпоинты (`/dev`-эндпоинты групп и сообщений, файлы, чаты, авторизация) | да |

## Фикстуры (`fixtures/`)

- `core.py` - настройки, `test_db`, `redis_connect`, `client`, автоочистка `test_media`
- `users.py` - `created_user_1..3`, `auth_tokens_user_*`, `auth_client_user_*`
- `dialogs.py`, `groups.py`, `messages.py`, `stickers.py` - данные, создаваемые напрямую через CRUD
  (общие функции `create_dialog`, `create_group`, `create_message`, `create_statuses`)
- `files.py` - временные файлы для загрузки
- `ws.py` - `ws_user_1..3` (подключенные поддельные клиенты), `ws_dispatcher`, `make_ws_client`

## Хелперы (`helpers/`)

- `assertions/` - `HttpAssertions`, `*DatabaseAssertions`, `FilesAssertions`, `WsAssertions`
- `ws.py` - `FakeWebSocket` (запоминает кадры сервера) и `WsClient` (`send` / `request` команд)
- `url_builder.py`, `factories.py`

## Как писать ws-тест

```python
async def test_example(ws_user_1, ws_user_2, created_group_user1_user2_user3):
    reply = await ws_user_1.request("group_update", {"group_id": str(...), "title": "New"})
    data = WsAssertions.assert_ack(reply)                       # ответ отправителю
    event = WsAssertions.assert_event(ws_user_2.ws, "group_updated")  # событие остальным
```
