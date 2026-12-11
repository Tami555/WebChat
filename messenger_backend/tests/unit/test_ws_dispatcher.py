"""Диспетчер ws-команд: ответы ack/error, валидация, ошибки (без БД)"""

import json
from contextlib import asynccontextmanager
from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import WebSocketDisconnect
from pydantic import BaseModel

from src.core.websocket.dispatcher import WebSocketDispatcher
from src.core.websocket.router import WsRouter
from src.exceptions import UserNotFoundError
from src.schemas.enums import WebSocketCommandType as T
from tests.helpers import FakeWebSocket
from tests.helpers.assertions import WsAssertions


class Echo(BaseModel):
    text: str


class Counter:
    """Фабрика "сессий": считает, сколько раз ее открывали"""

    def __init__(self):
        self.opened = 0
        self.closed = 0

    def __call__(self):
        @asynccontextmanager
        async def session():
            self.opened += 1
            try:
                yield "fake-session"
            finally:
                self.closed += 1

        return session()


@pytest.fixture
def sessions() -> Counter:
    return Counter()


@pytest.fixture
def router() -> WsRouter:
    router = WsRouter()

    @router.on(T.MESSAGE_CREATE, Echo)
    async def echo(ctx, data: Echo):
        return {"echo": data.text, "session": ctx.session}

    @router.on(T.PING)
    async def ping(ctx, data):
        return {"id": uuid4(), "at": datetime(2025, 1, 1)}  # UUID и datetime

    @router.on(T.TYPING, Echo, ack=False)
    async def typing(ctx, data: Echo):
        return "ignored"

    @router.on(T.GROUP_DELETE)
    async def not_found(ctx, data):
        raise UserNotFoundError()

    @router.on(T.GROUP_LEAVE)
    async def crash(ctx, data):
        raise RuntimeError("secret internal details")

    @router.on(T.GROUP_JOIN)
    async def disconnected(ctx, data):
        raise WebSocketDisconnect()

    @router.on(T.LEAVE_CHAT)
    async def nothing(ctx, data):
        return None

    return router


@pytest.fixture
def dispatcher(router, sessions) -> WebSocketDispatcher:
    return WebSocketDispatcher(router, session_factory=sessions)


@pytest.fixture
def ws() -> FakeWebSocket:
    return FakeWebSocket()


USER = SimpleNamespace(username="tanya")


async def send(dispatcher, ws, raw) -> list[dict]:
    await dispatcher.dispatch(raw, ws, USER)
    return ws.sent


class TestAck:
    async def test_ack_with_result_and_request_id(self, dispatcher, ws):
        frames = await send(
            dispatcher,
            ws,
            {"type": "message_create", "request_id": "r1", "data": {"text": "hi"}},
        )

        assert len(frames) == 1
        data = WsAssertions.assert_ack(frames[0], "r1")
        assert data["echo"] == "hi"

    async def test_ack_without_request_id(self, dispatcher, ws):
        frames = await send(
            dispatcher, ws, {"type": "message_create", "data": {"text": "hi"}}
        )

        WsAssertions.assert_ack(frames[0], None)

    async def test_command_without_data_field(self, dispatcher, ws):
        frames = await send(dispatcher, ws, {"type": "ping", "request_id": "p"})

        WsAssertions.assert_ack(frames[0], "p")

    async def test_ack_result_is_json_serializable(self, dispatcher, ws):
        frames = await send(dispatcher, ws, {"type": "ping", "request_id": "p"})

        data = WsAssertions.assert_ack(frames[0], "p")
        assert isinstance(data["id"], str)
        assert data["at"] == "2025-01-01T00:00:00"
        json.dumps(frames[0])

    async def test_ack_with_empty_result(self, dispatcher, ws):
        frames = await send(dispatcher, ws, {"type": "leave_chat", "request_id": "x"})

        assert WsAssertions.assert_ack(frames[0], "x") is None

    async def test_no_ack_when_disabled(self, dispatcher, ws):
        frames = await send(
            dispatcher, ws, {"type": "typing", "request_id": "t", "data": {"text": "a"}}
        )

        assert frames == []

    async def test_handler_gets_session_and_user(self, router, ws, sessions):
        seen = {}

        @router.on(T.MESSAGE_UPDATE)
        async def inspect(ctx, data):
            seen["ctx"] = ctx

        dispatcher = WebSocketDispatcher(router, session_factory=sessions)

        await dispatcher.dispatch({"type": "message_update"}, ws, USER)

        assert seen["ctx"].user is USER
        assert seen["ctx"].ws is ws
        assert seen["ctx"].session == "fake-session"


class TestSessions:
    async def test_new_session_for_every_command(self, dispatcher, ws, sessions):
        for _ in range(3):
            await dispatcher.dispatch(
                {"type": "message_create", "data": {"text": "x"}}, ws, USER
            )

        assert sessions.opened == 3
        assert sessions.closed == 3

    async def test_session_closed_after_handler_error(self, dispatcher, ws, sessions):
        await dispatcher.dispatch({"type": "group_leave"}, ws, USER)

        assert sessions.opened == sessions.closed == 1

    async def test_no_session_for_invalid_command(self, dispatcher, ws, sessions):
        """Сессия БД не открывается, если команда не прошла проверку"""
        await dispatcher.dispatch({"type": "unknown"}, ws, USER)
        await dispatcher.dispatch({"type": "message_create", "data": {}}, ws, USER)

        assert sessions.opened == 0


class TestErrors:
    async def test_unknown_command_type(self, dispatcher, ws):
        frames = await send(dispatcher, ws, {"type": "no_such", "request_id": "r"})

        WsAssertions.assert_error(
            frames[0], code="WebSocketCommandTypeNotFoundError", request_id="r"
        )

    async def test_app_exception_becomes_error_frame(self, dispatcher, ws):
        frames = await send(dispatcher, ws, {"type": "group_delete", "request_id": "r"})

        WsAssertions.assert_error(
            frames[0],
            code="UserNotFoundError",
            message="Пользователь не найден",
            request_id="r",
        )

    async def test_invalid_data(self, dispatcher, ws):
        frames = await send(
            dispatcher, ws, {"type": "message_create", "request_id": "r", "data": {}}
        )

        data = WsAssertions.assert_error(frames[0], code="ValidationError", request_id="r")
        assert "text" in data["message"]  # указано проблемное поле

    async def test_invalid_data_type(self, dispatcher, ws):
        frames = await send(
            dispatcher,
            ws,
            {"type": "message_create", "request_id": "r", "data": {"text": [1, 2]}},
        )

        WsAssertions.assert_error(frames[0], code="ValidationError", request_id="r")

    @pytest.mark.parametrize("raw", [[], "ping", 5, None, {"data": {}}])
    async def test_invalid_frame_structure(self, dispatcher, ws, raw):
        frames = await send(dispatcher, ws, raw)

        WsAssertions.assert_error(frames[0], code="ValidationError", request_id=None)

    async def test_too_long_request_id_is_rejected_but_echoed_truncated(
        self, dispatcher, ws
    ):
        frames = await send(dispatcher, ws, {"type": "ping", "request_id": "a" * 100})

        WsAssertions.assert_error(frames[0], code="ValidationError", request_id="a" * 64)

    async def test_unexpected_exception_does_not_leak_details(self, dispatcher, ws):
        frames = await send(dispatcher, ws, {"type": "group_leave", "request_id": "r"})

        data = WsAssertions.assert_error(frames[0], code="InternalError", request_id="r")
        assert data["message"] == "Внутренняя ошибка сервера"
        assert "secret" not in json.dumps(frames[0])

    async def test_only_one_reply_per_command(self, dispatcher, ws):
        await dispatcher.dispatch({"type": "group_delete", "request_id": "r"}, ws, USER)

        assert len(ws.sent) == 1

    async def test_disconnect_is_not_swallowed(self, dispatcher, ws):
        """Обрыв соединения должен дойти до эндпоинта, а не превратиться в error"""
        with pytest.raises(WebSocketDisconnect):
            await dispatcher.dispatch({"type": "group_join", "request_id": "r"}, ws, USER)

        assert ws.sent == []

    async def test_all_frames_have_uniform_format(self, dispatcher, ws):
        for raw in (
            {"type": "ping", "request_id": "1"},
            {"type": "unknown", "request_id": "2"},
            {"type": "group_leave", "request_id": "3"},
            [],
        ):
            await dispatcher.dispatch(raw, ws, USER)

        WsAssertions.assert_all_frames_valid(ws)
        assert len(ws.sent) == 4
