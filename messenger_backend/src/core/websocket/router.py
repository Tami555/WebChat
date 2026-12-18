from dataclasses import dataclass
from typing import Awaitable, Callable

from pydantic import BaseModel

from src.schemas.enums import WebSocketCommandType


@dataclass(frozen=True, slots=True)
class WsRoute:
    """Маршрут: обработчик, схема данных команды, нужно ли подтверждение (ack)"""

    handler: Callable[..., Awaitable]
    schema: type[BaseModel] | None
    ack: bool


class WsRouter:
    """
    Таблица маршрутов WebSocket-команд.
    Каждый сервис создает свой роутер, а главный
    объединяет их через include().
    """

    def __init__(self) -> None:
        self._routes: dict[str, WsRoute] = {}

    def on(
        self,
        msg_type: WebSocketCommandType,
        schema: type[BaseModel] | None = None,
        *,
        ack: bool = True,
    ):
        """
        Декоратор регистрации обработчика команды.

        schema - схема поля data команды (None, если данные не нужны).
        ack=True - отправителю уйдет ack с тем, что вернул обработчик.
        ack=False - отправителю ничего не уходит (если не было ошибки).
        """

        def decorator(handler: Callable[..., Awaitable]):
            self._add(msg_type, WsRoute(handler, schema, ack))
            return handler

        return decorator

    def include(self, other: "WsRouter") -> None:
        """Подключить маршруты другого роутера"""
        for msg_type, route in other._routes.items():
            self._add(msg_type, route)

    def get(self, msg_type: str) -> WsRoute | None:
        """Найти маршрут по типу команды"""
        return self._routes.get(msg_type)

    def _add(self, msg_type: str, route: WsRoute) -> None:
        """Добавление маршрута команды"""
        if msg_type in self._routes:
            raise ValueError(f"Обработчик для '{msg_type}' уже зарегистрирован")
        self._routes[msg_type] = route
