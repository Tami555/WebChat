from fastapi import status

from ..base import BaseAppException


class UnsupportedChatTypeError(BaseAppException):
    """Неподдерживаемый тип чата"""

    def __init__(self, chat_type: str):
        super().__init__(
            message=f"Неподдерживаемый тип чата: {chat_type}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class ConflictingMessageCursorsError(BaseAppException):
    """Передано больше одного курсора сообщений"""

    def __init__(self):
        super().__init__(
            message="Можно передать только один из параметров: before, after, around",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
