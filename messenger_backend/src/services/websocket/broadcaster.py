import logging
from dataclasses import dataclass, field
from typing import Iterable
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.redis import online_redis
from src.core.websocket import websocket_manager
from src.schemas import WebSocketEvent
from src.schemas.enums import ChatType
from src.services.chat_service import ChatService

logger = logging.getLogger(__name__)


@dataclass
class BroadcastResult:
    """Результат рассылки участникам"""

    online_users: set[str] = field(default_factory=set)
    offline_users: set[str] = field(default_factory=set)
    delivered_to: set[str] = field(default_factory=set)  # получили по ws
    read_by: set[str] = field(default_factory=set)  # получили и прочитали

    @property
    def not_read_by(self) -> set[str]:
        """Те, кто не прочитал (офлайн + онлайн, но не в этом чате)"""
        return self.offline_users | (self.online_users - self.read_by)


class Broadcaster:
    """Рассылка данных пользователям через WebSocket (общая для всех ws-сервисов)"""

    @staticmethod
    async def to_users(
        usernames: Iterable[str],
        event: WebSocketEvent,
        *,
        sender_username: str | None = None,
        chat: tuple[UUID, ChatType] | None = None,
    ) -> BroadcastResult:
        """
        Разослать событие (кадр WebSocketEvent) указанным пользователям (кто онлайн).
        sender_username - отправителю не отправляем (он получает ack/ответ).
        chat - если задан, то определяем, кто из получателей сейчас в этом чате
        и сразу прочел сообщение
        """
        payload = event.to_dict()
        usernames = set(usernames)
        all_online = await online_redis.get_all_online()

        online_users = usernames & all_online
        offline_users = usernames - all_online

        delivered_to: set[str] = set()
        read_by: set[str] = set()
        for username in online_users:
            if username == sender_username:
                continue
            try:
                success = await websocket_manager.send_to_user(
                    to_username=username, data=payload
                )
            except Exception:
                logger.exception(
                    "Не удалось отправить данные пользователю %s", username
                )
                continue
            if not success:
                continue
            delivered_to.add(username)
            if chat is not None and websocket_manager.get_user_chat(username) == chat:
                read_by.add(username)

        return BroadcastResult(
            online_users=online_users,
            offline_users=offline_users,
            delivered_to=delivered_to,
            read_by=read_by,
        )

    @staticmethod
    async def to_chat(
        chat_id: UUID,
        chat_type: ChatType,
        event: WebSocketEvent,
        session: AsyncSession,
        *,
        sender_username: str | None = None,
    ) -> BroadcastResult:
        """Разослать событие всем текущим участникам чата"""
        participants = await ChatService.get_chat_participants_username(
            chat_id=chat_id, chat_type=chat_type, session=session
        )
        return await Broadcaster.to_users(
            participants,
            event,
            sender_username=sender_username,
            chat=(chat_id, chat_type),
        )
