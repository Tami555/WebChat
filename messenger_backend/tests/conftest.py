"""
Корневой conftest: окружение и подключение модулей с фикстурами.

Сами фикстуры лежат в tests/fixtures/ (разнесены по областям), а здесь они
регистрируются через pytest_plugins. Для работы async-фикстур и тестов нужен
asyncio_mode = "auto" в настройках pytest (pyproject.toml / pytest.ini).
"""

import os

# Тестовое окружение должно быть выставлено ДО первого импорта src
os.environ["WEBCHAT_ENV_FILE"] = ".env.test"

pytest_plugins = [
    "tests.fixtures.core",  # настройки, БД, redis, http-клиент, очистка файлов
    "tests.fixtures.users",  # пользователи, токены, авторизованные клиенты
    "tests.fixtures.dialogs",
    "tests.fixtures.groups",
    "tests.fixtures.messages",  # сообщения и статусы чтения
    "tests.fixtures.stickers",
    "tests.fixtures.files",  # временные файлы для загрузки
    "tests.fixtures.ws",  # поддельные websocket, диспетчер, ws-клиенты
]
