from src.schemas import MessageCreateRequest, MessageUpdateRequest


class MessageCreateCommandData(MessageCreateRequest):
    """Команда создания сообщения"""


class MessageUpdateCommandData(MessageUpdateRequest):
    """Команда изменения сообщения"""
