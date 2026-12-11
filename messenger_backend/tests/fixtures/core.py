"""Базовые фикстуры: настройки, БД, redis, http-клиент, очистка тестовых файлов"""

import os
import shutil
import pytest
from httpx import AsyncClient, ASGITransport


@pytest.fixture(autouse=True)
def override_settings():
    """Каждый тест работает с настройками из .env.test"""
    from src.core.config import get_settings

    os.environ["WEBCHAT_ENV_FILE"] = ".env.test"
    get_settings.cache_clear()
    yield
    os.environ.pop("WEBCHAT_ENV_FILE", None)
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def clean_test_media():
    """После каждого теста удаляет тестовые файлы (папка test_media)"""
    yield
    from src.core.storage.file_manager import LocalFileManager

    media_dir = LocalFileManager.get_base_dir()
    # защита: боевую папку media никогда не трогаем
    if media_dir.name == "test_media" and media_dir.exists():
        shutil.rmtree(media_dir, ignore_errors=True)


@pytest.fixture
async def test_db():
    """Тестовая БД: таблицы создаются перед тестом и удаляются после"""
    from src.core.database import database_helper as test_helper

    await test_helper.create_database_tables()
    yield test_helper
    await test_helper.drop_database_tables()
    await test_helper.engine.dispose()


@pytest.fixture
async def redis_connect():
    """Подключение к redis"""
    from src.core.redis import redis_manager

    await redis_manager.connect()
    yield
    await redis_manager.disconnect()


def make_client(**kwargs) -> AsyncClient:
    """HTTP-клиент поверх приложения (без запуска сервера)"""
    from src.main import app

    return AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        timeout=30.0,
        **kwargs,
    )


@pytest.fixture
async def client(test_db):
    """HTTP клиент для тестирования эндпоинтов (без авторизации)"""
    async with make_client() as client:
        yield client
