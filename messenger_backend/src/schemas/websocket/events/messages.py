from src.schemas import (
    MessageResponse,
    MessageUpdateResponse,
    SystemMessageResponse,
    DeleteMessageResponse,
)


class MessageCreatedEventData(MessageResponse):
    """Событие создания сообщения"""


class MessageUpdatedEventData(MessageUpdateResponse):
    """Событие изменения сообщения"""


class MessageDeletedEventData(DeleteMessageResponse):
    """Событие удаления сообщения"""


class SystemMessageCreatedEventData(SystemMessageResponse):
    """Событие создания системного сообщения"""
