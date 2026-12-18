from fastapi import status

from ..base import BaseAppException


class WebSocketCommandTypeNotFoundError(BaseAppException):
    """Тип команды WebSocket не был найден"""

    def __init__(self):
        super().__init__(
            message="Тип WebSocket-команды не был найден",
            status_code=status.HTTP_404_NOT_FOUND,
        )
