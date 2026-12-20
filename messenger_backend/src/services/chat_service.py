from uuid import UUID
from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from src.crud import ChatCRUD
from src.models import Messages, Users
from src.schemas import (
    MessageResponse,
    MessagesPageResponse,
    MediaResponse,
    AllChatsResponse,
    DeleteChatMessagesResponse,
)
from src.schemas.enums import AvailableMediaType, ChatType, MessageType
from src.services.dialog_service import DialogService
from src.services.files import MessageFileService
from src.services.group_service import GroupService
from src.exceptions import (
    UnsupportedChatTypeError,
    ConflictingMessageCursorsError,
    MessageNotFoundError,
)


class ChatService:
    """Сервис для управления чатами (диалоги и группы)"""

    @staticmethod
    async def check_user_is_member(
        user_id: UUID,
        chat_id: UUID,
        chat_type: ChatType,
        session: AsyncSession,
    ) -> bool:
        """Проверить, является ли пользователь участником чата."""
        if chat_type is ChatType.DIALOGS:
            await DialogService.check_user_is_dialog_interlocutor(
                user_id=user_id, dialog_id=chat_id, session=session
            )
        elif chat_type is ChatType.GROUP:
            await GroupService.check_user_in_group_members(
                user_id=user_id, group_id=chat_id, session=session
            )
        else:
            raise UnsupportedChatTypeError(chat_type=chat_type)
        return True

    @staticmethod
    async def get_chat_participants_username(
        chat_id: UUID,
        chat_type: ChatType,
        session: AsyncSession,
    ) -> set[str]:
        """Получить имена пользователей участников чата."""
        if chat_type is ChatType.DIALOGS:
            return await DialogService.get_dialog_interlocutors_username(
                dialog_id=chat_id, session=session
            )
        if chat_type is ChatType.GROUP:
            return await GroupService.get_group_members_username(
                group_id=chat_id, session=session
            )
        raise UnsupportedChatTypeError(chat_type=chat_type)

    @staticmethod
    async def update_chat_last_message(
        chat_id: UUID,
        chat_type: ChatType,
        last_message: Messages,
        session: AsyncSession,
    ) -> None:
        """Обновить последнее сообщение в чате."""
        if chat_type is ChatType.DIALOGS:
            await DialogService.update_dialog_last_message(
                dialog_id=chat_id, last_message=last_message, session=session
            )
        elif chat_type is ChatType.GROUP:
            await GroupService.update_group_last_message(
                group_id=chat_id, last_message=last_message, session=session
            )
        else:
            raise ValueError(f"Неподдерживаемый тип чата: {chat_type}")

    @staticmethod
    async def get_chat_last_message(
        chat_id: UUID,
        chat_type: ChatType,
        session: AsyncSession,
    ) -> Messages | None:
        """Получить последнее сообщение в чате"""
        last_message = await ChatCRUD.get_last_message_by_chat(
            session=session,
            group_id=chat_id if chat_type is ChatType.GROUP else None,
            dialog_id=chat_id if chat_type is ChatType.DIALOGS else None,
        )
        return last_message
    
    @staticmethod
    async def purge_chat_messages(
        chat_id: UUID,
        chat_type: ChatType,
        session: AsyncSession,
    ) -> int:
        """Удалить все сообщения и файлы из чата"""
        deleted_count = await ChatCRUD.delete_messages_by_chat(
            session=session,
            group_id=chat_id if chat_type is ChatType.GROUP else None,
            dialog_id=chat_id if chat_type is ChatType.DIALOGS else None,
        )
        await MessageFileService.delete_chat_files(chat_id)
        return deleted_count

    @staticmethod
    async def delete_chat_messages(
        user: Users,
        chat_id: UUID,
        chat_type: ChatType,
        session: AsyncSession,
    ) -> DeleteChatMessagesResponse:
        """
        Очистить чат: удалить все сообщения и файлы, НЕ удаляя сам чат.
        В группе - только админ, в диалоге - любой из двух собеседников
        """
        if chat_type is ChatType.GROUP:
            group = await GroupService.get_group_by_id(chat_id, session)
            await GroupService.check_user_is_admin(user.id, group, session)
            
        elif chat_type is ChatType.DIALOGS:
            await DialogService.check_user_is_dialog_interlocutor(
                user_id=user.id, dialog_id=chat_id, session=session
            )
        else:
            raise UnsupportedChatTypeError(chat_type=chat_type)

        deleted_messages = await ChatService.purge_chat_messages(
            chat_id=chat_id, chat_type=chat_type, session=session
        )
        return DeleteChatMessagesResponse(
            chat_id=chat_id,
            chat_type=chat_type,
            deleted_messages=deleted_messages,
        )

    @staticmethod
    async def get_all_chats(user: Users, session: AsyncSession) -> AllChatsResponse:
        """Получить все чаты (диалоги и группы)"""
        groups = await GroupService.get_groups_by_user(user=user, session=session)
        dialogs = await DialogService.get_dialogs_by_user(user=user, session=session)
        return AllChatsResponse(dialogs=dialogs, groups=groups)

    @staticmethod
    async def get_messages_by_chat(
        user_id: UUID,
        chat_id: UUID,
        chat_type: ChatType,
        limit: int,
        session: AsyncSession,
        before: UUID | None = None,
        after: UUID | None = None,
        around: UUID | None = None,
    ) -> MessagesPageResponse:
        """
        Получить страницу сообщений чата (курсорная пагинация) и пометить
        полученные сообщения как прочитанные.

        Без курсора - самые новые сообщения; before - старше этого сообщения;
        after - новее этого сообщения; around - окно вокруг этого сообщения.
        """
        await ChatService.check_user_is_member(
            user_id=user_id, chat_id=chat_id, chat_type=chat_type, session=session
        )
        if sum(cursor is not None for cursor in (before, after, around)) > 1:
            raise ConflictingMessageCursorsError()

        dialog_id = chat_id if chat_type is ChatType.DIALOGS else None
        group_id = chat_id if chat_type is ChatType.GROUP else None

        # Курсор - сообщение именно этого чата
        cursors: dict[str, Messages] = {}
        for name, message_id in (("before", before), ("after", after), ("around", around)):
            if message_id is None:
                continue
            message = await ChatCRUD.get_message_in_chat(
                message_id, session, dialog_id=dialog_id, group_id=group_id
            )
            if message is None:
                raise MessageNotFoundError()
            cursors[name] = message

        messages, has_more_before, has_more_after = await ChatCRUD.get_messages_page(
            limit=limit,
            session=session,
            dialog_id=dialog_id,
            group_id=group_id,
            **cursors,
        )
        if messages:
            # Прочитанными становятся только полученные сообщения
            await ChatCRUD.mark_messages_as_read_by_chat(
                user_id=user_id,
                dialog_id=dialog_id,
                group_id=group_id,
                message_ids=[message.id for message in messages],
                session=session,
            )
        items = TypeAdapter(list[MessageResponse]).validate_python(
            messages, from_attributes=True
        )
        return MessagesPageResponse(
            items=items,
            has_more_before=has_more_before,
            has_more_after=has_more_after,
        )

    @staticmethod
    async def get_chat_media(
        user_id: UUID,
        chat_id: UUID,
        chat_type: ChatType,
        media_type: AvailableMediaType,
        page: int,
        limit: int,
        session: AsyncSession,
    ) -> MediaResponse:
        """Получить медиафайлы с пагинацией из чата."""

        group_id, dialog_id = None, None

        if chat_type is ChatType.GROUP:
            # Проверяем, является ли пользователь участником группы
            group = await GroupService.get_group_by_id(chat_id, session)
            if group.is_private:
                await GroupService.check_user_in_group_members(user_id, chat_id, session)
            group_id = chat_id

        elif chat_type is ChatType.DIALOGS:
            # Проверяем, является ли пользователь участником диалога
            await DialogService.check_user_is_dialog_interlocutor(user_id, chat_id, session)
            dialog_id = chat_id   

        else:
            raise UnsupportedChatTypeError(chat_type=chat_type)

        media_list, count = await ChatCRUD.get_chat_media(
            group_id=group_id,
            dialog_id=dialog_id,
            media_type=MessageType(media_type.value),
            page=page,
            limit=limit,
            session=session,
        )
        return MediaResponse(items=media_list, total=count, page=page, limit=limit)
