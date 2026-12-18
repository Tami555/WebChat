"""Помощники для тестирования websocket без реального сетевого соединения"""

from typing import Any


class FakeWebSocket:
    """
    Поддельный WebSocket: запоминает всё, что сервер отправил клиенту.
    Подходит и для диспетчера (ws.send_json), и для websocket_manager
    (accept / send_json / close).
    """

    def __init__(self) -> None:
        self.accepted = False
        self.closed = False
        self.sent: list[dict] = []  # все кадры, отправленные сервером

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, data: Any) -> None:
        self.sent.append(data)

    async def close(self) -> None:
        self.closed = True

    def frames(self, frame_type: str | None = None) -> list[dict]:
        """Все полученные кадры (или только кадры указанного type)"""
        if frame_type is None:
            return list(self.sent)
        return [frame for frame in self.sent if frame.get("type") == str(frame_type)]

    def clear(self) -> None:
        self.sent.clear()


class WsClient:
    """
    Клиент одного пользователя: отправляет команды через диспетчер и хранит
    его FakeWebSocket (туда же приходят события от других пользователей).
    """

    def __init__(self, user, dispatcher, ws: FakeWebSocket) -> None:
        self.user = user
        self.dispatcher = dispatcher
        self.ws = ws

    async def send(
        self,
        command_type: str,
        data: dict | None = None,
        request_id: str | None = "req-1",
    ) -> list[dict]:
        """Отправить команду, вернуть кадры, полученные этим клиентом в ответ"""
        raw = {"type": str(command_type), "request_id": request_id}
        if data is not None:
            raw["data"] = data
        before = len(self.ws.sent)
        await self.dispatcher.dispatch(raw, self.ws, self.user)
        return self.ws.sent[before:]

    async def request(self, command_type: str, data: dict | None = None) -> dict:
        """Отправить команду и вернуть единственный ответ (ack или error)"""
        frames = await self.send(command_type, data)
        replies = [f for f in frames if f["type"] in ("ack", "error")]
        assert len(replies) == 1, f"Ожидался один ack/error, получено: {frames}"
        return replies[0]
