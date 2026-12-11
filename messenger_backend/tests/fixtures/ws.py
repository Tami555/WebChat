"""Фикстуры для тестов websocket: поддельные сокеты, диспетчер, ws-клиенты"""

import pytest

from tests.helpers.ws import FakeWebSocket, WsClient


@pytest.fixture
async def ws_manager(redis_connect):
    """
    websocket_manager, готовый к тестам: после теста все подключения
    закрываются и пользователи убираются из online-списка redis.
    """
    from src.core.websocket import websocket_manager

    websocket_manager.server_id = "test-server"
    yield websocket_manager
    for username in list(websocket_manager.active_connections):
        await websocket_manager.disconnect(username)


@pytest.fixture
def ws_dispatcher(test_db):
    """Диспетчер ws-команд (боевой набор маршрутов, сессии из тестовой БД)"""
    from src.core.websocket.dispatcher import WebSocketDispatcher
    from src.core.websocket.routers import root_router

    return WebSocketDispatcher(root_router, session_factory=test_db.session_factory)


@pytest.fixture
def make_ws_client(ws_manager, ws_dispatcher):
    """
    Фабрика ws-клиентов: подключает пользователя (он становится online)
    и возвращает WsClient для отправки команд.
    """

    async def _make(user) -> WsClient:
        ws = FakeWebSocket()
        await ws_manager.connect(username=user.username, websocket=ws)
        return WsClient(user, ws_dispatcher, ws)

    return _make


@pytest.fixture
async def ws_user_1(make_ws_client, created_user_1):
    """Подключенный (online) пользователь-1"""
    return await make_ws_client(created_user_1)


@pytest.fixture
async def ws_user_2(make_ws_client, created_user_2):
    """Подключенный (online) пользователь-2"""
    return await make_ws_client(created_user_2)


@pytest.fixture
async def ws_user_3(make_ws_client, created_user_3):
    """Подключенный (online) пользователь-3"""
    return await make_ws_client(created_user_3)
