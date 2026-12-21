from src.schemas import (
    ChatRequest,
    MessageResponse,
    MessageUpdateResponse,
    SystemMessageResponse,
    DeleteMessageResponse,
)


class MessageCreatedEventData(MessageResponse, ChatRequest):
    """Событие создания сообщения"""


class MessageUpdatedEventData(MessageUpdateResponse, ChatRequest):
    """Событие изменения сообщения"""


class MessageDeletedEventData(DeleteMessageResponse):
    """Событие удаления сообщения"""


class SystemMessageCreatedEventData(SystemMessageResponse, ChatRequest):
    """Событие создания системного сообщения"""
