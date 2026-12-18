from tests.helpers.ws import FakeWebSocket

FRAME_KEYS = {"type", "request_id", "data"}


class WsAssertions:
    """Проверки websocket-кадров"""

    @staticmethod
    def assert_frame_format(frame: dict) -> None:
        """Любой кадр сервера имеет единый формат: type, request_id, data"""
        assert set(frame.keys()) == FRAME_KEYS, f"Неверный формат кадра: {frame}"

    @staticmethod
    def assert_ack(frame: dict, request_id: str | None = "req-1"):
        """Проверка ack: возвращает data"""
        WsAssertions.assert_frame_format(frame)
        assert frame["type"] == "ack", f"Ожидался ack, получено: {frame}"
        assert frame["request_id"] == request_id
        return frame["data"]

    @staticmethod
    def assert_error(
        frame: dict,
        code: str | None = None,
        message: str | None = None,
        request_id: str | None = "req-1",
    ) -> dict:
        """Проверка error: возвращает data ({code, message})"""
        WsAssertions.assert_frame_format(frame)
        assert frame["type"] == "error", f"Ожидался error, получено: {frame}"
        assert frame["request_id"] == request_id
        data = frame["data"]
        assert set(data.keys()) == {"code", "message"}
        if code is not None:
            assert data["code"] == code
        if message is not None:
            assert data["message"] == message
        return data

    @staticmethod
    def assert_event(ws: FakeWebSocket, event_type: str) -> dict:
        """Проверка, что получено ровно одно событие нужного типа: возвращает data"""
        events = ws.frames(event_type)
        assert len(events) == 1, f"Событий {event_type}: {len(events)}, кадры: {ws.sent}"
        WsAssertions.assert_frame_format(events[0])
        assert events[0]["request_id"] is None, "У событий request_id всегда null"
        return events[0]["data"]

    @staticmethod
    def assert_no_event(ws: FakeWebSocket, event_type: str) -> None:
        """Проверка, что событий нужного типа не было"""
        assert not ws.frames(event_type), f"Лишнее событие {event_type}: {ws.sent}"

    @staticmethod
    def assert_all_frames_valid(ws: FakeWebSocket) -> None:
        """Все кадры, полученные клиентом, имеют единый формат"""
        for frame in ws.sent:
            WsAssertions.assert_frame_format(frame)
