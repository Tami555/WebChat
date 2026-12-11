import pytest
from pydantic import BaseModel

from src.core.websocket.router import WsRouter
from src.core.websocket.routers import root_router
from src.schemas.enums import WebSocketCommandType as T


class Data(BaseModel):
    value: int


async def handler(ctx, data):
    return data


class TestWsRouter:
    def test_register_and_get(self):
        router = WsRouter()
        router.on(T.MESSAGE_CREATE, Data)(handler)

        route = router.get(T.MESSAGE_CREATE)

        assert route.handler is handler
        assert route.schema is Data
        assert route.ack is True

    def test_get_by_plain_string(self):
        """Тип команды приходит от клиента строкой"""
        router = WsRouter()
        router.on(T.MESSAGE_CREATE, Data)(handler)

        assert router.get("message_create") is not None

    def test_unknown_type_returns_none(self):
        assert WsRouter().get("no_such_command") is None

    def test_ack_flag_and_no_schema(self):
        router = WsRouter()
        router.on(T.PING, ack=False)(handler)

        route = router.get(T.PING)

        assert route.schema is None
        assert route.ack is False

    def test_decorator_returns_original_handler(self):
        router = WsRouter()

        assert router.on(T.PING)(handler) is handler

    def test_duplicate_registration_fails(self):
        router = WsRouter()
        router.on(T.PING)(handler)

        with pytest.raises(ValueError):
            router.on(T.PING)(handler)

    def test_include_merges_routes(self):
        first, second, main = WsRouter(), WsRouter(), WsRouter()
        first.on(T.PING)(handler)
        second.on(T.LEAVE_CHAT)(handler)

        main.include(first)
        main.include(second)

        assert main.get(T.PING) is not None
        assert main.get(T.LEAVE_CHAT) is not None

    def test_include_conflict_fails(self):
        first, second, main = WsRouter(), WsRouter(), WsRouter()
        first.on(T.PING)(handler)
        second.on(T.PING)(handler)
        main.include(first)

        with pytest.raises(ValueError):
            main.include(second)


class TestRootRouter:
    """Боевой набор маршрутов приложения"""

    @pytest.mark.parametrize("command_type", list(T))
    def test_every_command_type_has_a_handler(self, command_type):
        assert root_router.get(command_type) is not None

    def test_only_typing_has_no_ack(self):
        without_ack = {t for t in T if not root_router.get(t).ack}

        assert without_ack == {T.TYPING}

    @pytest.mark.parametrize("command_type", [T.PING, T.LEAVE_CHAT])
    def test_commands_without_data(self, command_type):
        assert root_router.get(command_type).schema is None

    @pytest.mark.parametrize(
        "command_type",
        [t for t in T if t not in (T.PING, T.LEAVE_CHAT)],
    )
    def test_other_commands_validate_data_with_a_schema(self, command_type):
        assert root_router.get(command_type).schema is not None
