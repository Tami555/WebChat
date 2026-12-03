from src.schemas import ChatRequest


class JoinChatCommandData(ChatRequest):
    """Команда входа в чат"""


class TypingCommandData(ChatRequest):
    """Команда установки статуса печатания в чате"""

    is_typing: bool = True
