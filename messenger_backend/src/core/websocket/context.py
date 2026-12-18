from dataclasses import dataclass
from fastapi import WebSocket
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Users


@dataclass(slots=True)
class WsContext:
    """Контекст обработки одной WebSocket-команды"""

    ws: WebSocket
    user: Users
    session: AsyncSession  # создается на каждую команду и закрывается после нее
