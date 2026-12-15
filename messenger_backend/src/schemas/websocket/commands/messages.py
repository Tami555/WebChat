from src.schemas import MessageCreateRequest, MessageUpdateRequest, MessageIdRequest


class MessageCreateCommandData(MessageCreateRequest):
    """Команда создания сообщения"""


class MessageUpdateCommandData(MessageUpdateRequest):
    """Команда изменения сообщения"""


class MessageDeleteCommandData(MessageIdRequest):
    """Команда удаления сообщения"""
