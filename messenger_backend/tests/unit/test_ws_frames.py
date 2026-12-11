import json
from datetime import datetime
from typing import Any
from uuid import uuid4
import pytest
from pydantic import BaseModel, ValidationError

from src.schemas import WebSocketCommand, WebSocketEvent
from src.schemas.enums import WebSocketEventType, ChatType


class TestWebSocketCommand:
    def test_minimal_command(self):
        command = WebSocketCommand.model_validate({"type": "ping"})

        assert command.type == "ping"
        assert command.request_id is None
        assert command.data == {}

    def test_full_command(self):
        command = WebSocketCommand.model_validate(
            {"type": "group_update", "request_id": "a1", "data": {"title": "x"}}
        )

        assert command.request_id == "a1"
        assert command.data == {"title": "x"}

    def test_type_is_required(self):
        with pytest.raises(ValidationError):
            WebSocketCommand.model_validate({"data": {}})

    def test_request_id_max_length(self):
        WebSocketCommand.model_validate({"type": "ping", "request_id": "a" * 64})

        with pytest.raises(ValidationError):
            WebSocketCommand.model_validate({"type": "ping", "request_id": "a" * 65})

    @pytest.mark.parametrize("data", [[], "text", 5])
    def test_data_must_be_object(self, data):
        with pytest.raises(ValidationError):
            WebSocketCommand.model_validate({"type": "ping", "data": data})


class Payload(BaseModel):
    id: Any
    created_at: datetime
    chat_type: ChatType


class TestWebSocketEvent:
    def test_frame_has_uniform_format(self):
        event = WebSocketEvent(type=WebSocketEventType.ACK, request_id="a1", data={"x": 1})

        assert event.to_dict() == {"type": "ack", "request_id": "a1", "data": {"x": 1}}

    def test_defaults(self):
        frame = WebSocketEvent(type=WebSocketEventType.TYPING).to_dict()

        assert frame == {"type": "typing", "request_id": None, "data": None}

    def test_all_event_types_serialize_to_string_value(self):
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
            "chat_type": "group",
        }
        json.dumps(frame)  # не падает

    def test_dict_with_uuid_in_data(self):
        group_id = uuid4()

        frame = WebSocketEvent(
            type=WebSocketEventType.ACK, data={"group_id": group_id}
        ).to_dict()

        assert frame["data"] == {"group_id": str(group_id)}
        json.dumps(frame)

    def test_list_of_models_in_data(self):
        items = [
            Payload(id=1, created_at=datetime(2025, 1, 1), chat_type=ChatType.DIALOGS)
        ]

        frame = WebSocketEvent(type=WebSocketEventType.ACK, data=items).to_dict()

        assert frame["data"][0]["chat_type"] == "dialog"
