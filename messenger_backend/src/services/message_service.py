import datetime
from uuid import UUID
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.services.chat_service import ChatService
from src.services.sticker_service import StickerService
from src.services.file_service import FileService

from src.crud import MessageCRUD
from src.models import Messages, Users
from src.schemas.enums import ChatType, MessageType
from src.schemas import (
    MessageCreateRequest,
    UploadMessageFileRequest,
    DownloadMessageFileRequest,
    DeleteMessageFileRequest,
    SystemMessageCreateRequest,
)
from src.exceptions import (
    MissedDataForMessageTypeError,
    MessageNotFoundError,
    FutureTimestampMessageError,
)


class MessageService:
    """Сервис для управления сообщениями"""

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
        return await FileService.download_message_file(download_data)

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
        return await FileService.delete_message_file(delete_data)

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
            reply_message = await MessageCRUD.get_message_by_id(
                message_data.reply_message_id, session
            )
            if reply_message is None:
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
