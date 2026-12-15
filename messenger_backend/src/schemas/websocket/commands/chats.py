from src.schemas import ChatRequest


class JoinChatCommandData(ChatRequest):
    """Команда входа в чат"""


class DeleteChatMessagesCommandData(ChatRequest):
    """Команда удаления всех сообщений чата"""


class TypingCommandData(ChatRequest):
    """Команда установки статуса печатания в чате"""

    is_typing: bool = True
