import datetime
import logging
from pathlib import Path
from uuid import UUID
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.services.chat_service import ChatService
from src.services.sticker_service import StickerService
from src.services.file_service import FileService

from src.crud import MessageCRUD
from src.models import Messages, Users
from src.schemas.enums import ChatType, MessageType, AvailableMediaType
from src.schemas import (
    MessageCreateRequest,
    MessageUpdateRequest,
    MessageUpdateResponse,
    UploadMessageFileRequest,
    DownloadMessageFileRequest,
    DeleteMessageFileRequest,
    SystemMessageCreateRequest,
)
from src.utils.files import get_content_type_by_extension, get_file_type_for_message
from src.exceptions import (
    MissedDataForMessageTypeError,
    MessageNotFoundError,
    FutureTimestampMessageError,
    MessageChangeTimeExpiredError,
    UserIsNotMessageSenderError,
    MessageBecomeEmptyError,
    SystemMessagesNotChangedError,
    InvalidMessageUpdateError,
    EmptyChangeMessageError,
    ReplyMessageCannotReferToItself,
    ContradictoryMessageUpdateError,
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
    ) -> str:
        """Сохранение файла сообщения"""
        # Проверка, что пользователь - участник
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=upload_data.chat_id,
            chat_type=upload_data.chat_type,
            session=session,
        )
        return await FileService.upload_message_file(
            upload_data, upload_file, user.username
        )

    @staticmethod
    async def download_message_file(
        download_data: DownloadMessageFileRequest,
        user: Users,
        session: AsyncSession,
    ) -> tuple[bytes, str, str]:
        """Скачивание файла сообщения"""
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=download_data.chat_id,
            chat_type=download_data.chat_type,
            session=session,
        )
        return await FileService.download_message_file(download_data.file_path)

    @staticmethod
    async def delete_message_file(
        delete_data: DeleteMessageFileRequest,
        user: Users,
        session: AsyncSession,
    ) -> bool:
        """Удаление файла сообщения"""
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=delete_data.chat_id,
            chat_type=delete_data.chat_type,
            session=session,
        )
        return await FileService.delete_file(delete_data.file_path)

    @staticmethod
    async def create_message(
        user: Users,
        session: AsyncSession,
        message_data: MessageCreateRequest,
    ) -> Messages:
        """Создание сообщения в чате"""
        # Проверка, что отправитель является участником чата
        await ChatService.check_user_is_member(
            user_id=user.id,
            chat_id=message_data.chat_id,
            chat_type=message_data.chat_type,
            session=session,
        )
        # Проверка на тип сообщения и наличие его содержимого
        match message_data.message_type:
            case msg_type if (
                msg_type in [MessageType.TEXT, MessageType.SYSTEM]
                and message_data.content is None
            ):
                raise MissedDataForMessageTypeError(msg_type, ("content",))

            case msg_type if (
                msg_type is MessageType.STICKER and message_data.sticker_id is None
            ):
                raise MissedDataForMessageTypeError(msg_type, ("sticker_id",))

            case msg_type if (
                msg_type in [MessageType.IMAGE, MessageType.VOICE, MessageType.FILE]
                and message_data.file_url is None
            ):
                raise MissedDataForMessageTypeError(msg_type, ("message_file",))

        # Проверка существования сообщения ответа
        if message_data.reply_message_id is not None:
            await MessageService.get_message_by_id(
                message_data.reply_message_id, session
            )

        # Проверка существования стикера
        if message_data.message_type is MessageType.STICKER:
            await StickerService.get_sticker_by_id(message_data.sticker_id, session)

        # Проверка, что дата сообщения не в будущем
        if message_data.created_at > datetime.datetime.now():
            raise FutureTimestampMessageError()

        # Создание
        new_message = Messages(
            sender_id=user.id,
            dialog_id=(
                message_data.chat_id
                if message_data.chat_type is ChatType.DIALOGS
                else None
            ),
            group_id=(
                message_data.chat_id
                if message_data.chat_type is ChatType.GROUP
                else None
            ),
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
        return await MessageCRUD.get_message_by_id_with_relationships(
            created_message.id, session
        )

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
        updated_data = MessageUpdateResponse(
            id=message.id,
            chat_id=message.dialog_id or message.group_id,
            type=message.type,
            content=message.content,
            reply_message_id=message.reply_to_id,
            sticker_id=message.sticker_id,
            file_url=message.file_url,
        )

        if message_data.content is not None:
            updated_data.content = message_data.content

        elif message_data.content_delete is True:
            updated_data.content = None
            updated_data.content_delete = True

        if message_data.reply_message_delete is True:
            updated_data.reply_message_delete = True
            updated_data.reply_message_id = None

        elif message_data.reply_message_id is not None:
            if message_data.reply_message_id == message_data.id:
                raise ReplyMessageCannotReferToItself()

            if message_data.reply_message_id != updated_data.reply_message_id:
                await MessageService.get_message_by_id(
                    message_data.reply_message_id, session
                )
                updated_data.reply_message_id = message_data.reply_message_id

        if message_data.sticker_id is not None:
            if message_data.sticker_id != updated_data.sticker_id:
                await StickerService.get_sticker_by_id(message_data.sticker_id, session)
                updated_data.sticker_id = message_data.sticker_id

        old_file_url = message.file_url
        if message_data.file_delete is True:
            if updated_data.file_url is None and updated_data.content is None:
                raise MessageBecomeEmptyError()
            updated_data.file_delete = True
            updated_data.file_url = None
            updated_data.type = MessageType.TEXT

        elif message_data.file_url is not None:
            if message_data.file_url != updated_data.file_url:
                new_media_type = get_file_type_for_message(
                    get_content_type_by_extension(Path(message_data.file_url).suffix)
                )
                if new_media_type is None:
                    raise InvalidMessageUpdateError()

                updated_data.file_url = message_data.file_url
                updated_data.type = new_media_type

        has_content = updated_data.content is not None and bool(
            updated_data.content.strip()
        )
        has_file = updated_data.file_url is not None
        has_sticker = updated_data.sticker_id is not None

        if not (has_content or has_file or has_sticker):
            raise MessageBecomeEmptyError()

        if updated_data.type is MessageType.TEXT and not has_content:
            raise MessageBecomeEmptyError()

        if updated_data.type in AvailableMediaType and not has_file:
            raise MessageBecomeEmptyError()

        if updated_data.type is MessageType.STICKER and not has_sticker:
            raise MessageBecomeEmptyError()

        # Обновляем сообщение
        message.content = updated_data.content
        message.file_url = updated_data.file_url
        message.sticker_id = updated_data.sticker_id
        message.reply_to_id = updated_data.reply_message_id
        message.type = updated_data.type
        message.is_edited = True
        message.edited_at = datetime.datetime.now()
        await MessageCRUD.update_message(message, session)

        # Удаляем старый файл
        if old_file_url is not None and old_file_url != updated_data.file_url:
            deleted = await FileService.delete_file(old_file_url)
            if not deleted:
                logger.warning(
                    "Старый файл сообщения не был найден/удален: %s", old_file_url
                )

        return updated_data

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
        file_url = await MessageService.upload_message_file(
            upload_data=UploadMessageFileRequest(
                chat_id=chat_id,
                chat_type=chat_type,
                file_type=file_type or MessageType.FILE,
            ),
            upload_file=message_file,
            user=user,
            session=session,
        )
        message_data.file_url = file_url
        message_data.file_delete = None
        try:
            response = await MessageService.update_message(
                user=user,
                session=session,
                message_data=message_data,
            )
        except Exception:
            try:
                deleted = await FileService.delete_file(file_url)
                if not deleted:
                    logger.warning(
                        "Загруженный файл сообщения не был найден: %s", file_url
                    )
            except Exception:
                logger.exception(
                    "Не удалось удалить файл после неудачного редактирования"
                )
            raise
        return response

    @staticmethod
    async def create_system_message(
        session: AsyncSession,
        message_data: SystemMessageCreateRequest,
    ) -> Messages:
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

        # Обновляем last_message в чате
        await ChatService.update_chat_last_message(
            chat_id=message_data.chat_id,
            chat_type=message_data.chat_type,
            last_message=created_message,
            session=session,
        )
        return created_message

    @staticmethod
    async def create_message_statuses(
        message: Messages,
        read_users_ids: list[UUID],
        not_read_users_ids: list[UUID],
        read_at: datetime.datetime,
        session: AsyncSession,
    ) -> None:
        """Создание статусов чтения сообщения для участников"""
        return await MessageCRUD.create_message_statuses(
            message=message,
            read_users_ids=read_users_ids,
            not_read_users_ids=not_read_users_ids,
            read_at=read_at,
            session=session,
        )

    @staticmethod
    async def create_message_for_developers(
        user: Users,
        session: AsyncSession,
        message_data: MessageCreateRequest,
        message_file: UploadFile | None = None,
    ) -> Messages:
        """Создание сообщения в чате для разработчиков (полностью http)"""
        # Сохраняем файл сообщения, если он есть
        if message_file is not None:
            save_file_url = await MessageService.upload_message_file(
                upload_data=UploadMessageFileRequest(
                    chat_id=message_data.chat_id,
                    chat_type=message_data.chat_type,
                    file_type=message_data.message_type,
                ),
                upload_file=message_file,
                user=user,
                session=session,
            )
            message_data.file_url = save_file_url

        new_message = await MessageService.create_message(
            user=user, session=session, message_data=message_data
        )
        return new_message
