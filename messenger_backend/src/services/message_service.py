import datetime
import logging
from typing import Any
from uuid import UUID
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.services.chat_service import ChatService
from src.services.sticker_service import StickerService
from src.services.files import MessageFileService

from src.crud import MessageCRUD, ChatCRUD
from src.models import Messages, Users
from src.schemas.enums import ChatType, MessageType, AvailableMediaType
from src.schemas import (
    MessageCreateRequest,
    MessageUpdateRequest,
    MessageUpdateResponse,
    DeleteMessageResponse,
    UploadMessageFileRequest,
    DownloadMessageFileRequest,
    DownloadMessageFileResponse,
    SystemMessageCreateRequest,
    SystemMessageResponse,
    MessageResponse,
    FileURLResponse,
)
from src.utils.files import get_file_type_for_message
from src.exceptions import (
    MissedDataForMessageTypeError,
    MessageNotFoundError,
    FutureTimestampMessageError,
    MessageChangeTimeExpiredError,
    MessageDeleteTimeExpiredError,
    UserCannotDeleteMessageError,
    InvalidMessageContentError,
    SystemMessageCreationForbiddenError,
    FileAlreadyAttachedError,
    UnsupportedMessageTypeError,
    UserIsNotMessageSenderError,
    MessageBecomeEmptyError,
    SystemMessagesNotChangedError,
    InvalidMessageUpdateError,
    EmptyChangeMessageError,
    ReplyMessageCannotReferToItself,
    ContradictoryMessageUpdateError,
    NotCorrectMessageTypeForFileTypeError
)

logger = logging.getLogger(__name__)


class MessageService:
    """Сервис для управления сообщениями"""

    @staticmethod
    async def get_message_by_id(message_id: UUID, session: AsyncSession) -> Messages:
        """Получение сообщения по id"""
        message = await MessageCRUD.get_message_by_id(message_id, session)
        if message is None:
            raise MessageNotFoundError()
        return message

    @staticmethod
    async def get_message_chat(
        message_id: UUID, session: AsyncSession
    ) -> tuple[UUID, ChatType]:
        """Получить id и тип чата, к которому относится сообщение"""
        message = await MessageService.get_message_by_id(message_id, session)
        chat_id = message.dialog_id or message.group_id
        chat_type = ChatType.GROUP if message.dialog_id is None else ChatType.DIALOGS
        return chat_id, chat_type

    @staticmethod
    async def upload_message_file(
        upload_data: UploadMessageFileRequest,
        upload_file: UploadFile,
        user: Users,
        session: AsyncSession,
    ) -> FileURLResponse:
        """Загрузка файла сообщения (только участник чата)"""

        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=upload_data.chat_id,
            chat_type=upload_data.chat_type,
            session=session,
        )
        return await MessageFileService.upload(data=upload_data, file=upload_file, user=user)

    @staticmethod
    async def download_message_file(
        download_data: DownloadMessageFileRequest,
        user: Users,
        session: AsyncSession,
    ) -> DownloadMessageFileResponse:
        """Скачивание файла сообщения (только участник чата)"""

        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=download_data.chat_id,
            chat_type=download_data.chat_type,
            session=session,
        )
        return await MessageFileService.download(data=download_data)
    
    @staticmethod
    async def delete_unused_file(
        chat_id: UUID, file_url: str, session: AsyncSession
    ) -> None:
        """
        Удалить загруженный файл, если сообщение с ним не создалось
        Файл, прикрепленный к какому-либо сообщению, не удаляется
        """
        try:
            if await MessageCRUD.is_file_url_used(file_url, session):
                return
        except Exception:
            # Не смогли проверить - файл на всякий случай оставляем
            logger.exception("Не удалось проверить, используется ли файл")
            return
        await MessageFileService.delete_unused(chat_id, file_url)

    @staticmethod
    async def create_message(
        user: Users,
        session: AsyncSession,
        message_data: MessageCreateRequest,
    ) -> MessageResponse:
        """Создание сообщения в чате"""

        dialog_id = message_data.chat_id if message_data.chat_type is ChatType.DIALOGS else None
        group_id = message_data.chat_id if message_data.chat_type is ChatType.GROUP else None
        
        # Проверка, что отправитель является участником чата
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=message_data.chat_id,
            chat_type=message_data.chat_type,
            session=session,
        )
        # Системные сообщения пользователь создать не может
        if message_data.message_type is MessageType.SYSTEM:
            raise SystemMessageCreationForbiddenError()

        # Проверка на необходимые данные и 
        # на противоречие содержимому этого типа сообщения
        msg_type = message_data.message_type
        missed_data: list[str] = []
        forbidden: list[str] = []
        if msg_type is MessageType.STICKER:
            # необходимые данные для этого типа
            if message_data.sticker_id is None:
                missed_data.append("sticker_id")
            # противоречие содержимому
            if message_data.content is not None:
                forbidden.append("content")
            if message_data.file_url is not None:
                forbidden.append("file_url") 

        elif msg_type is MessageType.TEXT:
            # необходимые данные для этого типа
            if message_data.content is None:
                missed_data.append("content")
            # противоречие содержимому
            if message_data.sticker_id is not None:
                forbidden.append("sticker_id")        
            if message_data.file_url is not None:
                forbidden.append("file_url")

        elif msg_type in AvailableMediaType:
            # необходимые данные для этого типа
            if message_data.file_url is None:
                missed_data.append("file_url")
            # противоречие содержимому
            if message_data.sticker_id is not None:
                forbidden.append("sticker_id")
        else:
            raise UnsupportedMessageTypeError(msg_type)

        if missed_data:
            raise MissedDataForMessageTypeError(msg_type, tuple(missed_data))            
        if forbidden:
            raise InvalidMessageContentError(msg_type, tuple(forbidden))

        # Файл должен лежать в папке этого чата и не быть прикреплен к другому сообщению
        if message_data.file_url is not None:
            MessageFileService.ensure_belongs_to_chat(
                message_data.file_url, message_data.chat_id
            )
            if await MessageCRUD.is_file_url_used(message_data.file_url, session):
                raise FileAlreadyAttachedError()
            # Проверка соответствия типа сообщения и типа файла
            media_type = MessageFileService.get_message_type(message_data.file_url)
            if media_type is None or media_type != message_data.message_type:
                raise NotCorrectMessageTypeForFileTypeError(message_data.message_type, message_data.file_url)

        # Проверка существования сообщения ответа и на пренадлежность его к этому чату
        if message_data.reply_message_id is not None:
            message = await ChatCRUD.get_message_in_chat(
                message_data.reply_message_id,
                session, 
                group_id=group_id,
                dialog_id=dialog_id
            )
            if message is None:
                raise MessageNotFoundError()

        # Проверка существования стикера
        if message_data.message_type is MessageType.STICKER:
            await StickerService.get_sticker_by_id(message_data.sticker_id, session)

        # Проверка, что дата сообщения не в будущем
        if message_data.created_at > datetime.datetime.now():
            raise FutureTimestampMessageError()

        # Создание
        new_message = Messages(
            sender_id=user.id,
            dialog_id=dialog_id,
            group_id=group_id,
            type=message_data.message_type,
            content=message_data.content,
            file_url=message_data.file_url,
            sticker_id=message_data.sticker_id,
            reply_to_id=message_data.reply_message_id,
            created_at=message_data.created_at,
        )
        created_message = await MessageCRUD.create_message(new_message, session)

        # Обновляем last_message
        await ChatService.update_chat_last_message(
            chat_id=message_data.chat_id,
            chat_type=message_data.chat_type,
            last_message=created_message,
            session=session,
        )
        created_message = await MessageCRUD.get_message_by_id_with_relationships(
            created_message.id, session
        )
        return MessageResponse.model_validate(created_message)

    @staticmethod
    async def update_message(
        user: Users,
        session: AsyncSession,
        message_data: MessageUpdateRequest,
    ) -> MessageUpdateResponse:
        """Изменение сообщения"""

        # Проверка на пустое сообщение
        if not message_data.model_dump(exclude={"id"}, exclude_none=True):
            raise EmptyChangeMessageError()

        message = await MessageCRUD.get_message_by_id_with_relationships(
            message_data.id, session
        )
        if message is None:
            raise MessageNotFoundError()
        if message.type is MessageType.SYSTEM:
            raise SystemMessagesNotChangedError()
        if message.sender_id != user.id:
            raise UserIsNotMessageSenderError()
        if (
            datetime.datetime.now() - message.created_at
            > get_settings().message.editing_time
        ):
            raise MessageChangeTimeExpiredError()

        # Противоречивые изменения
        if (
            (message_data.content is not None and message_data.content_delete is True)
            or (
                message_data.reply_message_id is not None
                and message_data.reply_message_delete is True
            )
            or (message_data.file_url is not None and message_data.file_delete is True)
        ):
            raise ContradictoryMessageUpdateError()

        # Разрешенные изменения исходе из типа сообщения
        can_update_content = (
            message.type is MessageType.TEXT or message.type in AvailableMediaType
        )
        if (
            message_data.content is not None or message_data.content_delete is True
        ) and not can_update_content:
            raise InvalidMessageUpdateError()

        if message_data.file_url is not None and not can_update_content:
            raise InvalidMessageUpdateError()

        if message_data.file_delete is True and message.type not in AvailableMediaType:
            raise InvalidMessageUpdateError()

        if (
            message_data.sticker_id is not None
            and message.type is not MessageType.STICKER
        ):
            raise InvalidMessageUpdateError()

        # Формируем изменения
        new_type = message.type
        new_content = message.content
        new_reply_id = message.reply_to_id
        new_sticker_id = message.sticker_id
        new_file_url = message.file_url

        # content
        if message_data.content is not None:
            new_content = message_data.content
        elif message_data.content_delete is True:
            new_content = None

        # reply
        if message_data.reply_message_delete is True:
            new_reply_id = None
        elif message_data.reply_message_id is not None:
            if message_data.reply_message_id == message_data.id:
                raise ReplyMessageCannotReferToItself()
            if message_data.reply_message_id != new_reply_id:
                await MessageService.get_message_by_id(
                    message_data.reply_message_id, session
                )
                new_reply_id = message_data.reply_message_id

        # sticker
        if (
            message_data.sticker_id is not None
            and message_data.sticker_id != new_sticker_id
        ):
            await StickerService.get_sticker_by_id(message_data.sticker_id, session)
            new_sticker_id = message_data.sticker_id

        # file
        old_file_url = message.file_url
        if message_data.file_delete is True:
            new_file_url = None
            new_type = MessageType.TEXT
        elif (
            message_data.file_url is not None and message_data.file_url != new_file_url
        ):
            MessageFileService.ensure_belongs_to_chat(
                message_data.file_url, message.dialog_id or message.group_id
            )
            if await MessageCRUD.is_file_url_used(message_data.file_url, session):
                raise FileAlreadyAttachedError()
            new_media_type = MessageFileService.get_message_type(message_data.file_url)
            if new_media_type is None:
                raise InvalidMessageUpdateError()
            new_file_url = message_data.file_url
            new_type = new_media_type

        # Валидация итогового состояния
        has_content = new_content is not None and bool(new_content.strip())
        has_file = new_file_url is not None
        has_sticker = new_sticker_id is not None

        if not (has_content or has_file or has_sticker):
            raise MessageBecomeEmptyError()
        if new_type is MessageType.TEXT and not has_content:
            raise MessageBecomeEmptyError()
        if new_type in AvailableMediaType and not has_file:
            raise MessageBecomeEmptyError()
        if new_type is MessageType.STICKER and not has_sticker:
            raise MessageBecomeEmptyError()

        # Записываем изменния и применяем их
        changes: dict[str, Any] = {}
        if new_content != message.content:
            changes["content"] = new_content
            message.content = new_content
        if new_reply_id != message.reply_to_id:
            changes["reply_message_id"] = new_reply_id
            message.reply_to_id = new_reply_id
        if new_sticker_id != message.sticker_id:
            changes["sticker_id"] = new_sticker_id
            message.sticker_id = new_sticker_id
        if new_file_url != message.file_url:
            changes["file_url"] = new_file_url
            message.file_url = new_file_url
        if new_type != message.type:
            changes["type"] = new_type
            message.type = new_type
        message.is_edited = True
        message.edited_at = datetime.datetime.now()
        await MessageCRUD.update_message(message, session)

        # Удаляем старый файл (если заменили/удалили)
        if old_file_url is not None and old_file_url != new_file_url:
            deleted = await MessageFileService.delete(old_file_url)
            if not deleted:
                logger.warning(
                    "Старый файл сообщения не был найден/удален: %s", old_file_url
                )

        if not changes:
            raise EmptyChangeMessageError()

        return MessageUpdateResponse(
            id=message.id,
            chat_id=message.dialog_id or message.group_id,
            changes=changes,
        )

    @staticmethod
    async def delete_message(
        user: Users,
        message_id: UUID,
        session: AsyncSession,
    ) -> DeleteMessageResponse:
        """Удаление сообщения (только отправитель и только в течение deletion_time)"""
        message = await MessageService.get_message_by_id(message_id, session)

        # Проверка прав на удаление
        if message.sender_id != user.id:
            raise UserCannotDeleteMessageError()
        # Проверка времени удаления
        if (
            datetime.datetime.now() - message.created_at
            > get_settings().message.deletion_time
        ):
            raise MessageDeleteTimeExpiredError()

        chat_id = message.dialog_id or message.group_id
        chat_type = ChatType.GROUP if message.dialog_id is None else ChatType.DIALOGS
        file_url = message.file_url

        await MessageCRUD.delete_message(message.id, session)
        # Файл удаляем после удаления записи
        if file_url:
            deleted = await MessageFileService.delete(file_url)
            if not deleted:
                logger.warning("Файл удаленного сообщения не найден: %s", file_url)

        # Если удалили последнее сообщение, последним становится предыдущее
        last_message = await ChatService.get_chat_last_message(chat_id, chat_type, session)
        if last_message is not None and message_id != last_message.id:
            await ChatService.update_chat_last_message(
                chat_id=chat_id,
                chat_type=chat_type,
                last_message=last_message,
                session=session,
            )

        return DeleteMessageResponse(
            message_id=message_id,
            chat_id=chat_id,
            chat_type=chat_type,
            deleted_at=datetime.datetime.now(),
        )

    @staticmethod
    async def create_system_message(
        session: AsyncSession,
        message_data: SystemMessageCreateRequest,
    ) -> SystemMessageResponse:
        """Создание системного сообщения (без отправителя)"""
        new_message = Messages(
            sender_id=None,
            dialog_id=(
                message_data.chat_id
                if message_data.chat_type == ChatType.DIALOGS
                else None
            ),
            group_id=(
                message_data.chat_id
                if message_data.chat_type == ChatType.GROUP
                else None
            ),
            type=MessageType.SYSTEM,
            content=message_data.content,
            created_at=message_data.created_at,
        )
        created_message = await MessageCRUD.create_message(new_message, session)
        response = SystemMessageResponse.model_validate(created_message)
        # Обновляем last_message в чате
        await ChatService.update_chat_last_message(
            chat_id=message_data.chat_id,
            chat_type=message_data.chat_type,
            last_message=created_message,
            session=session,
        )
        return response

    @staticmethod
    async def create_message_statuses(
        message_id: UUID,
        read_users_ids: list[UUID],
        not_read_users_ids: list[UUID],
        read_at: datetime.datetime,
        session: AsyncSession,
    ) -> None:
        """Создание статусов чтения сообщения для участников"""
        return await MessageCRUD.create_message_statuses(
            message_id=message_id,
            read_users_ids=read_users_ids,
            not_read_users_ids=not_read_users_ids,
            read_at=read_at,
            session=session,
        )

    @staticmethod
    async def update_message_for_developers(
        user: Users,
        session: AsyncSession,
        message_data: MessageUpdateRequest,
        message_file: UploadFile | None = None,
    ) -> MessageUpdateResponse:
        """Изменение сообщения для разработчиков (полностью http)"""
        if message_file is None:
            response = await MessageService.update_message(
                user=user,
                session=session,
                message_data=message_data,
            )
            return response

        chat_id, chat_type = await MessageService.get_message_chat(
            message_data.id, session
        )

        # Сохраняем файл
        file_type = get_file_type_for_message(message_file.content_type or "")
        uploaded = await MessageFileService.upload(
            data=UploadMessageFileRequest(
                chat_id=chat_id,
                chat_type=chat_type,
                file_type=file_type or MessageType.FILE,
            ),
            file=message_file,
            user=user,
        )
        file_url = uploaded.file_url
        message_data.file_url = file_url
        message_data.file_delete = None
        try:
            response = await MessageService.update_message(
                user=user,
                session=session,
                message_data=message_data,
            )
        except Exception:
            await MessageFileService.delete_unused(chat_id, file_url)
            raise
        return response

    @staticmethod
    async def create_message_for_developers(
        user: Users,
        session: AsyncSession,
        message_data: MessageCreateRequest,
        message_file: UploadFile | None = None,
    ) -> MessageResponse:
        """Создание сообщения в чате для разработчиков (полностью http)"""
        # Сохраняем файл сообщения, если он есть
        if message_file is not None:
            if message_data.message_type not in AvailableMediaType:
                raise NotCorrectMessageTypeForFileTypeError(message_data.message_type, message_file.content_type)
            uploaded = await MessageFileService.upload(
                data=UploadMessageFileRequest(
                    chat_id=message_data.chat_id,
                    chat_type=message_data.chat_type,
                    file_type=AvailableMediaType(message_data.message_type),
                ),
                file=message_file,
                user=user,
            )
            message_data.file_url = uploaded.file_url

        new_message = await MessageService.create_message(
            user=user, session=session, message_data=message_data
        )
        return new_message
