import datetime
import logging
from uuid import UUID
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import (
    GroupNotFoundError,
    UserIsNotGroupMemberError,
    DialogNotFoundError,
    UserIsNotDialogInterlocutorError,
)
from src.models import Users
from src.schemas import (
    # запросы
    MessageCreateRequest,
    MessageUpdateRequest,
    SystemMessageCreateRequest,
    # ответы
    MessageUpdateResponse,
    MessageResponse,
    # события
    MessageCreatedEventData,
    MessageUpdatedEventData,
    SystemMessageCreatedEventData,
    WebSocketEvent,
    # команды
    MessageCreateCommandData,
    MessageUpdateCommandData,
)
from src.schemas.enums import WebSocketEventType as E
from src.services import MessageService, UserService, FileService
from src.services.websocket.broadcaster import Broadcaster
from src.utils.notifications import get_notification_manager

logger = logging.getLogger(__name__)

# Ошибки доступа к чату: файл при них не трогаем
_CHAT_ACCESS_ERRORS = (
    GroupNotFoundError,
    UserIsNotGroupMemberError,
    DialogNotFoundError,
    UserIsNotDialogInterlocutorError,
)


class MessageWsService:
    """WebSocket-сервис сообщений"""

    @staticmethod
    async def _delete_unused_file(chat_id: UUID, file_url: str) -> None:
        """Удалить загруженный файл, если сообщение не создалось."""
        path = Path(file_url)
        if path.parts[:3] != ("user_files", "chats", str(chat_id)):
            logger.warning("Файл вне папки чата не удален: %s", file_url)
            return
        logger.warning("Файл сообщения будет удален")
        await FileService.delete_file(file_url)

    @staticmethod
    async def create_message(
        user: Users,
        message_data: MessageCreateCommandData,
        session: AsyncSession,
    ) -> MessageResponse:
        """Создать сообщение, разослать участникам, создать статусы чтения"""
        try:
            created_message = await MessageService.create_message(
                user=user,
                session=session,
                message_data=MessageCreateRequest(**message_data.model_dump()),
            )
        except _CHAT_ACCESS_ERRORS:
            raise
        except Exception:
            if message_data.file_url is not None:
                await MessageWsService._delete_unused_file(
                    message_data.chat_id, message_data.file_url
                )
            raise

        event = WebSocketEvent(
            type=E.MESSAGE_CREATED,
            data=MessageCreatedEventData(**created_message.model_dump()),
        )
        result = await Broadcaster.to_chat(
            message_data.chat_id,
            message_data.chat_type,
            event,
            session,
            sender_username=user.username,
        )
        # Кто не прочитал сообщение
        not_read_by = result.not_read_by - {user.username}

        # Создаем статусы чтения
        read_users_ids = await UserService.get_user_ids_by_usernames(
            result.read_by, session
        )
        not_read_users_ids = await UserService.get_user_ids_by_usernames(
            not_read_by, session
        )
        await MessageService.create_message_statuses(
            message_id=created_message.id,
            read_users_ids=read_users_ids,
            not_read_users_ids=not_read_users_ids,
            read_at=datetime.datetime.now(),
            session=session,
        )
        # Push-уведомления тем, кому не доставили по ws
        notification_to = (
            result.offline_users | (result.online_users - result.delivered_to)
        ) - {user.username}
        if notification_to:
            notification_manager = get_notification_manager()
            await notification_manager.send_bulk_notification(
                usernames=list(notification_to),
                message=created_message,
            )
        return created_message

    @staticmethod
    async def update_message(
        user: Users,
        message_data: MessageUpdateCommandData,
        session: AsyncSession,
    ) -> MessageUpdateResponse:
        """Изменить сообщение, разослать изменение участникам чата"""
        message_response = await MessageService.update_message(
            user=user,
            session=session,
            message_data=MessageUpdateRequest(**message_data.model_dump()),
        )
        chat_id, chat_type = await MessageService.get_message_chat(
            message_data.id, session
        )
        event = WebSocketEvent(
            type=E.MESSAGE_UPDATED,
            data=MessageUpdatedEventData(**message_response.model_dump()),
        )
        await Broadcaster.to_chat(
            chat_id,
            chat_type,
            event,
            session,
            sender_username=user.username,
        )
        return message_response

    @staticmethod
    async def create_system_message(
        system_message_data: SystemMessageCreateRequest,
        session: AsyncSession,
    ) -> None:
        """Создание системного сообщения, разослать участникам"""
        created_message = await MessageService.create_system_message(
            session=session,
            message_data=system_message_data,
        )
        event = WebSocketEvent(
            type=E.SYSTEM_MESSAGE_CREATED,
            data=SystemMessageCreatedEventData(**created_message.model_dump()),
        )
        await Broadcaster.to_chat(
            system_message_data.chat_id,
            system_message_data.chat_type,
            event,
            session,
        )
