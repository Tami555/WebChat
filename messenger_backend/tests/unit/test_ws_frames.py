import json
from datetime import datetime
from typing import Any
from uuid import uuid4
import pytest
from pydantic import BaseModel, ValidationError

from src.schemas import WebSocketCommand, WebSocketEvent
from src.schemas.enums import WebSocketEventType, ChatType


class TestWebSocketCommand:
    """Тесты формата команды клиента (кадр клиент -> сервер)"""

    def test_minimal_command(self):
        """Тест: достаточно одного type, request_id=None, data={}"""
        command = WebSocketCommand.model_validate({"type": "ping"})

        assert command.type == "ping"
        assert command.request_id is None
        assert command.data == {}

    def test_full_command(self):
        """Тест: команда с type, request_id и data"""
        command = WebSocketCommand.model_validate(
            {"type": "group_update", "request_id": "a1", "data": {"title": "x"}}
        )

        assert command.request_id == "a1"
        assert command.data == {"title": "x"}

    def test_type_is_required(self):
        """Тест: без type команда невалидна"""
        with pytest.raises(ValidationError):
            WebSocketCommand.model_validate({"data": {}})

    def test_request_id_max_length(self):
        """Тест: request_id до 64 символов допустим, 65 -> ошибка"""
        WebSocketCommand.model_validate({"type": "ping", "request_id": "a" * 64})

        with pytest.raises(ValidationError):
            WebSocketCommand.model_validate({"type": "ping", "request_id": "a" * 65})

    @pytest.mark.parametrize("data", [[], "text", 5])
    def test_data_must_be_object(self, data):
        """Тест: data должен быть объектом (не список, строка или число)"""
        with pytest.raises(ValidationError):
            WebSocketCommand.model_validate({"type": "ping", "data": data})


class Payload(BaseModel):
    """Тестовые данные кадра: UUID, datetime и Enum для проверки сериализации"""

    id: Any
    created_at: datetime
    chat_type: ChatType


class TestWebSocketEvent:
    """Тесты единого формата кадра сервера (type, request_id, data)"""

    def test_frame_has_uniform_format(self):
        """Тест: кадр состоит ровно из type, request_id и data"""
        event = WebSocketEvent(type=WebSocketEventType.ACK, request_id="a1", data={"x": 1})

        assert event.to_dict() == {"type": "ack", "request_id": "a1", "data": {"x": 1}}

    def test_defaults(self):
        """Тест: по умолчанию request_id и data равны None"""
        frame = WebSocketEvent(type=WebSocketEventType.TYPING).to_dict()

        assert frame == {"type": "typing", "request_id": None, "data": None}

    def test_all_event_types_serialize_to_string_value(self):
        """Тест: любой тип события превращается в строку-значение, формат кадра сохраняется"""
        for event_type in WebSocketEventType:
            frame = WebSocketEvent(type=event_type).to_dict()

            assert frame["type"] == event_type.value
            assert set(frame) == {"type", "request_id", "data"}

    def test_nested_model_is_json_serializable(self):
        """UUID, datetime и Enum внутри data превращаются в строки"""
        obj_id = uuid4()
        payload = Payload(
            id=obj_id, created_at=datetime(2025, 1, 2, 3, 4, 5), chat_type=ChatType.GROUP
        )

        frame = WebSocketEvent(type=WebSocketEventType.MESSAGE_CREATED, data=payload).to_dict()

        assert frame["data"] == {
            "id": str(obj_id),
            "created_at": "2025-01-02T03:04:05",
            "chat_type": ChatType.GROUP,
        }
        json.dumps(frame)  # не падает

    def test_dict_with_uuid_in_data(self):
        """Тест: UUID внутри словаря data превращается в строку"""
        group_id = uuid4()

        frame = WebSocketEvent(
            type=WebSocketEventType.ACK, data={"group_id": group_id}
        ).to_dict()

        assert frame["data"] == {"group_id": str(group_id)}
        json.dumps(frame)

    def test_list_of_models_in_data(self):
        """Тест: список моделей в data сериализуется, Enum превращается в значение"""
        items = [
            Payload(id=1, created_at=datetime(2025, 1, 1), chat_type=ChatType.DIALOGS)
        ]

        frame = WebSocketEvent(type=WebSocketEventType.ACK, data=items).to_dict()

        assert frame["data"][0]["chat_type"] == ChatType.DIALOGS


class TestDeleteEventFrames:
    """Тесты кадров событий удаления"""

    def test_message_deleted_frame(self):
        """Тест: кадр message_deleted сериализуется (UUID, datetime, Enum -> строки)"""
        from src.schemas import MessageDeletedEventData

        message_id, chat_id = uuid4(), uuid4()
        data = MessageDeletedEventData(
            message_id=message_id,
            chat_id=chat_id,
            chat_type=ChatType.DIALOGS,
            deleted_at=datetime(2025, 1, 2, 3, 4, 5),
        )

        frame = WebSocketEvent(type=WebSocketEventType.MESSAGE_DELETED, data=data).to_dict()

        assert frame == {
            "type": "message_deleted",
            "request_id": None,
            "data": {
                "message_id": str(message_id),
                "chat_id": str(chat_id),
                "chat_type": ChatType.DIALOGS,
                "deleted_at": "2025-01-02T03:04:05",
            },
        }
        json.dumps(frame)

    def test_chat_messages_deleted_frame(self):
        """Тест: кадр chat_messages_deleted содержит счётчик и username удалившего"""
        from src.schemas import ChatMessagesDeletedEventData

        chat_id = uuid4()
        data = ChatMessagesDeletedEventData(
            chat_id=chat_id,
            chat_type=ChatType.GROUP,
            deleted_messages=5,
            deleted_by="tami",
        )

        frame = WebSocketEvent(
            type=WebSocketEventType.CHAT_MESSAGES_DELETED, data=data
        ).to_dict()

        assert frame["type"] == "chat_messages_deleted"
        assert frame["data"] == {
            "chat_id": str(chat_id),
            "chat_type": ChatType.GROUP,
            "deleted_messages": 5,
            "deleted_by": "tami",
        }
        json.dumps(frame)


class TestDialogDeletedFrame:
    """Тест кадра события удаления диалога"""

    def test_dialog_deleted_frame(self):
        """Тест: кадр dialog_deleted сериализуется (UUID -> строка), формат единый"""
        from src.schemas import DialogDeletedEventData

        dialog_id = uuid4()
        data = DialogDeletedEventData(dialog_id=dialog_id, deleted_by="tami")

        frame = WebSocketEvent(type=WebSocketEventType.DIALOG_DELETED, data=data).to_dict()

        assert frame == {
            "type": "dialog_deleted",
            "request_id": None,
            "data": {"dialog_id": str(dialog_id), "deleted_by": "tami"},
        }
        json.dumps(frame)
