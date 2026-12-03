from typing import Any
from pydantic import BaseModel, Field

from src.schemas.enums import WebSocketEventType


class WebSocketCommand(BaseModel):
    """
    Формат кадра от клиента к серверу (команда):

    type - что сделать, data - данные команды, request_id - необязателен: если клиент его
    передал, то ответ (ack/error) придет с тем же request_id.
    """

    type: str  # значение WebSocketCommandType
    request_id: str | None = Field(default=None, max_length=64)
    data: dict[str, Any] = Field(default_factory=dict)


class WebSocketEvent(BaseModel):
    """
    Формат кадра от сервера к клиенту (событие):

    - ack / error: ответ на команду клиента, request_id = request_id команды (если есть)
    - data - содержимое кадра (схема зависит от type)
    """

    type: WebSocketEventType
    request_id: str | None = None
    data: Any = None

    def to_dict(self) -> dict:
        """Сериализация кадра (json)"""
        return self.model_dump(mode="json")
