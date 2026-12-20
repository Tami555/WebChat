from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Users, Dialogs, Messages
from src.crud import DialogCRUD, ChatCRUD
from src.schemas import (
    ChatResponse,
    CreateDialogRequest,
    DialogDetailResponse,
    DeleteDialogResponse,
)
from src.schemas.enums import ChatType
from src.exceptions import (
    DialogAlreadyExistsError,
    DialogWithOneUserError,
    DialogNotFoundError,
    UserIsNotDialogInterlocutorError,
)
from .user_service import UserService


class DialogService:
    """Сервис чатов для двоих (диалогов)"""

    @staticmethod
    async def get_dialog_by_id(dialog_id: UUID, session: AsyncSession) -> Dialogs:
        """Получение диалога по id"""
        dialog = await DialogCRUD.get_dialog_by_id(dialog_id, session)
        if dialog is None:
            raise DialogNotFoundError()
        return dialog

    @staticmethod
    async def check_user_is_dialog_interlocutor(
        user_id: UUID,
        dialog_id: UUID,
        session: AsyncSession,
    ) -> bool:
        """Проверка, что пользователь является одним из собеседников диалога"""
        # проверка, что диалог существует
        dialog = await DialogService.get_dialog_by_id(dialog_id, session)
        # проверка, является ли пользователь одним из собеседников
        if dialog.user1_id != user_id and dialog.user2_id != user_id:
            raise UserIsNotDialogInterlocutorError()
        return True

    @staticmethod
    async def get_dialog_interlocutors_username(
        dialog_id: UUID, session: AsyncSession
    ) -> set[str]:
        """Получение username-участников диалога"""
        await DialogService.get_dialog_by_id(dialog_id, session)
        dialog = await DialogCRUD.get_dialog_by_id_with_relationships(
            dialog_id, session
        )
        return {dialog.user1.username, dialog.user2.username}

    @staticmethod
    async def update_dialog_last_message(
        dialog_id: UUID,
        last_message: Messages,
        session: AsyncSession,
    ) -> None:
        """Обновление последнего сообщения в диалоге"""
        dialog = await DialogService.get_dialog_by_id(dialog_id, session)
        await DialogCRUD.set_last_message(dialog, last_message, session)

    @staticmethod
    async def delete_dialog(
        user: Users,
        dialog_id: UUID,
        session: AsyncSession,
    ) -> DeleteDialogResponse:
        """Удаление диалога вместе со всеми сообщениями и файлами (любой собеседник)"""
        from src.services.chat_service import ChatService

        await DialogService.check_user_is_dialog_interlocutor(
            user.id, dialog_id, session
        )
        deleted_messages = await ChatService.purge_chat_messages(
            chat_id=dialog_id,
            chat_type=ChatType.DIALOGS,
            session=session,
        )
        await DialogCRUD.delete_dialog(dialog_id, session)
        return DeleteDialogResponse(
            dialog_id=dialog_id, deleted_messages=deleted_messages
        )

    @staticmethod
    async def get_dialogs_by_user(
        user: Users, session: AsyncSession
    ) -> list[ChatResponse]:
        """Получение всех чатов-диалогов, в которых состоит пользователь"""
        dialogs = await DialogCRUD.dialogs_by_user(user_id=user.id, session=session)
        chats = []
        for dialog in dialogs:
            unread_count = await ChatCRUD.unread_count_message_by_chat(
                dialog_id=dialog.id, user_id=user.id, session=session
            )
            interlocutor = (
                dialog.user2 if dialog.user1_id == user.id else dialog.user1
            )  # TODO: свое именование (контакт)
            chat = ChatResponse(
                id=dialog.id,
                title=interlocutor.first_name or interlocutor.username,
                avatar_url=interlocutor.avatar_url,
                last_message=dialog.last_message,
                unread_count_message=unread_count,
            )
            chats.append(chat)
        return chats

    @staticmethod
    async def create_dialog(
        creator: Users,
        dialog_data: CreateDialogRequest,
        session: AsyncSession,
    ) -> DialogDetailResponse:
        """Создание диалога"""
        # проверка, что собеседник не равен автору
        if creator.id == dialog_data.interlocutor:
            raise DialogWithOneUserError()
        
        # проверка существования собеседника
        await UserService.get_user_by_id(
            user_id=dialog_data.interlocutor, session=session
        )
        # проверка на уже имеющийся диалог
        if (
            await DialogCRUD.get_dialog_between_users(
                user1_id=creator.id, user2_id=dialog_data.interlocutor, session=session
            )
            is not None
        ):
            raise DialogAlreadyExistsError()

        new_dialog = await DialogCRUD.create_dialog(
            creator_id=creator.id,
            interlocutor_id=dialog_data.interlocutor,
            session=session,
        )
        response = await DialogCRUD.get_dialog_by_id_with_relationships(
            new_dialog.id, session
        )
        return DialogDetailResponse.model_validate(response)

    # Информация о диалоге - это профиль собеседника (UserService),
    # а собственное имя собеседника (контакт) - будущий сервис контактов
