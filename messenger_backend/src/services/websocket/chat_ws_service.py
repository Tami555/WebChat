from sqlalchemy.ext.asyncio import AsyncSession

from src.core.websocket import websocket_manager
from src.models import Users
from src.schemas import (
    JoinChatCommandData,
    TypingCommandData,
    TypingEventData,
    DeleteChatMessagesCommandData,
    DeleteChatMessagesResponse,
    ChatMessagesDeletedEventData,
    WebSocketEvent,
)
from src.schemas.enums import WebSocketEventType as E
from src.services.chat_service import ChatService
from src.services.websocket.broadcaster import Broadcaster


class ChatWsService:
    """WebSocket-сервис чатов"""

    @staticmethod
    async def join_to_chat(
        user: Users, data: JoinChatCommandData, session: AsyncSession
    ) -> None:
        """Войти в чат (находиться в сети чата)"""
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=data.chat_id,
            chat_type=data.chat_type,
            session=session,
        )
        websocket_manager.set_user_chat(user.username, data.chat_id, data.chat_type)

    @staticmethod
    def leave_chat(user: Users) -> None:
        """Выйти из чата"""
        websocket_manager.clear_user_chat(user.username)

    @staticmethod
    async def broadcast_typing_status(
        user: Users, data: TypingCommandData, session: AsyncSession
    ) -> None:
        """Уведомить участников чата о статусе печатания"""
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=data.chat_id,
            chat_type=data.chat_type,
            session=session,
        )
        event = WebSocketEvent(
            type=E.TYPING,
            data=TypingEventData(
                chat_id=data.chat_id,
                chat_type=data.chat_type,
                is_typing=data.is_typing,
                username=user.username,
            ),
        )
        await Broadcaster.to_chat(
            data.chat_id,
            data.chat_type,
            event,
            session,
            sender_username=user.username,
        )

    @staticmethod
    async def delete_chat_messages(
        user: Users,
        data: DeleteChatMessagesCommandData,
        session: AsyncSession,
    ) -> DeleteChatMessagesResponse:
        """Удалить все сообщения чата, сообщить об этом остальным участникам"""
        response = await ChatService.delete_chat_messages(
            user, data.chat_id, data.chat_type, session
        )
        event = WebSocketEvent(
            type=E.CHAT_MESSAGES_DELETED,
            data=ChatMessagesDeletedEventData(
                **response.model_dump(), deleted_by=user.username
            ),
        )
        await Broadcaster.to_chat(
            data.chat_id,
            data.chat_type,
            event,
            session,
            sender_username=user.username,
        )
        return response
