from src.schemas import MessageResponse, MessageUpdateResponse, SystemMessageResponse


class MessageCreatedEventData(MessageResponse):
    """Событие создания сообщения"""


class MessageUpdatedEventData(MessageUpdateResponse):
    """Событие изменения сообщения"""


class SystemMessageCreatedEventData(SystemMessageResponse):
    """Событие создания системного сообщения"""
