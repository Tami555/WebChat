from uuid import UUID
from typing import Optional, TypeVar
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Users, Messages, Dialogs, Groups, GroupMembers
from src.schemas.enums import GroupMemberRole, MessageType
from src.crud import MessageCRUD

T = TypeVar("T")


class DatabaseAssertions:
    """Базовые проверки БД"""

    @staticmethod
    async def assert_exists(
        session: AsyncSession, model_class: T, **filters
    ) -> Optional[T]:
        """Проверяет, что запись существует в БД"""
        from sqlalchemy import select

        stmt = select(model_class).filter_by(**filters)
        result = await session.execute(stmt)
        obj = result.scalar_one_or_none()

        assert obj is not None
        return obj

    @staticmethod
    async def assert_not_exists(
        session: AsyncSession, model_class: T, **filters
    ) -> None:
        """Проверяет, что запись НЕ существует в БД"""
        from sqlalchemy import select

        stmt = select(model_class).filter_by(**filters)
        result = await session.execute(stmt)
        obj = result.scalar_one_or_none()

        assert obj is None


class UserDatabaseAssertions:
    """Проверки для пользователей в БД"""

    @staticmethod
    async def assert_user_exists(
        session: AsyncSession,
        phone: str,
        expected_username: Optional[str] = None,
    ) -> Users | None:
        """Проверяет, что пользователь существует и возвращает его"""
        user = await DatabaseAssertions.assert_exists(session, Users, phone=phone)
        if expected_username:
            assert user.username == expected_username
        assert user.phone == phone
        return user

    @staticmethod
    async def assert_user_not_exists(session: AsyncSession, phone: str) -> None:
        """Проверяет, что пользователь НЕ существует"""
        await DatabaseAssertions.assert_not_exists(session, Users, phone=phone)


class MessageDatabaseAssertions:
    """Проверки для сообщений в БД"""

    @staticmethod
    async def assert_message_exists(
        session: AsyncSession,
        message_id: UUID,
        sender_id: UUID,
        content: Optional[str] = None,
    ) -> Messages | None:
        """Проверяет, что сообщение существует и возвращает его"""
        message = await DatabaseAssertions.assert_exists(
            session, Messages, id=message_id
        )
        assert message.content == content
        assert message.sender_id == sender_id
        return message

    @staticmethod
    async def assert_message_not_exists(session: AsyncSession, message_id: UUID):
        """Проверяет, что сообщения нет в БД"""
        await DatabaseAssertions.assert_not_exists(session, Messages, id=message_id)

    @staticmethod
    async def assert_messages_count(
        session: AsyncSession,
        expected: int,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ):
        """Проверяет, сколько сообщений в чате (диалоге или группе)"""
        from sqlalchemy import select, func

        stmt = (
            select(func.count())
            .select_from(Messages)
            .where(Messages.dialog_id == dialog_id, Messages.group_id == group_id)
        )
        assert await session.scalar(stmt) == expected

    @staticmethod
    async def assert_no_message_statuses(session: AsyncSession, message_id: UUID):
        """Проверяет, что у сообщения нет статусов чтения"""
        assert await MessageCRUD.get_message_statuses(message_id, session) == []

    @staticmethod
    async def assert_message_is_read(
        session: AsyncSession,
        message_id: UUID,
        user_id: UUID,
    ):
        """Проверяет, что сообщение имеет статус "прочитано" для пользователя c user_id"""
        statuses = await MessageCRUD.get_message_statuses(message_id, session)
        for status in statuses:
            if status.user_id == user_id:
                assert status.is_read is True
                assert status.read_at is not None

    @staticmethod
    async def assert_message_status(
        session: AsyncSession,
        message_id: UUID,
        user_id: UUID,
        is_read: bool,
    ):
        """Проверяет, что у пользователя ЕСТЬ статус сообщения и он равен is_read"""
        statuses = await MessageCRUD.get_message_statuses(message_id, session)
        user_statuses = [status for status in statuses if status.user_id == user_id]
        assert len(user_statuses) == 1, f"Статусов у пользователя: {len(user_statuses)}"
        assert user_statuses[0].is_read is is_read
        if is_read:
            assert user_statuses[0].read_at is not None

    @staticmethod
    async def assert_no_message_status(
        session: AsyncSession,
        message_id: UUID,
        user_id: UUID,
    ):
        """Проверяет, что у пользователя нет статуса сообщения (например, отправитель)"""
        statuses = await MessageCRUD.get_message_statuses(message_id, session)
        assert all(status.user_id != user_id for status in statuses)

    @staticmethod
    async def assert_reply_to_message(
        session: AsyncSession,
        message_id: UUID,
        reply_to_id: UUID,
        content: Optional[str] = None,
    ):
        """Проверяет, что сообщение имеет reply_to_id (id ответного сообщения)"""
        message = await MessageCRUD.get_message_by_id(message_id, session)
        assert message.content == content
        assert message.reply_to_id == reply_to_id

    @staticmethod
    async def assert_sticker_message(
        session: AsyncSession,
        message_id: UUID,
        sticker_id: UUID,
    ):
        """Проверяет, что сообщение типа STICKER имеет sticker_id"""
        message = await MessageCRUD.get_message_by_id(message_id, session)
        assert message.type == MessageType.STICKER
        assert message.sticker_id == sticker_id

    @staticmethod
    async def assert_message_is_system(
        session: AsyncSession,
        message_id: UUID,
        expected_content: str,
    ):
        """Проверяет, что сообщение системное и содержит нужный текст"""

        message = await DatabaseAssertions.assert_exists(
            session, Messages, id=message_id
        )
        assert message.type == MessageType.SYSTEM
        assert message.content == expected_content
        assert (
            message.sender_id is None
        ), "У системного сообщения не должно быть отправителя"

        return message


class DialogDatabaseAssertions:
    """Проверки для диалогов в БД"""

    @staticmethod
    async def assert_dialog_exists(
        session: AsyncSession,
        user1_id: UUID,
        user2_id: UUID,
    ):
        """Проверяет, что диалог существует и возвращает его"""
        dialog = await DatabaseAssertions.assert_exists(
            session,
            Dialogs,
            user1_id=user1_id,
            user2_id=user2_id,
        )
        assert dialog is not None
        return dialog

    @staticmethod
    async def assert_last_message(
        session: AsyncSession,
        dialog_id: UUID,
        last_message_id: UUID,
    ):
        """Проверяет, последнее сообщение в диалоге по его id"""
        dialog = await DatabaseAssertions.assert_exists(session, Dialogs, id=dialog_id)
        assert dialog.last_message_id == last_message_id

    @staticmethod
    async def assert_no_last_message(session: AsyncSession, dialog_id: UUID):
        """Проверяет, что у диалога нет последнего сообщения"""
        dialog = await DatabaseAssertions.assert_exists(session, Dialogs, id=dialog_id)
        assert dialog.last_message_id is None


class GroupDatabaseAssertions:
    """Проверки для группы в БД"""

    @staticmethod
    async def assert_group_exists(
        session: AsyncSession,
        group_id: UUID,
        expected_title: str,
        expected_created_by: UUID,
    ):
        """Проверяет, что группа существует и возвращает ее"""
        group = await DatabaseAssertions.assert_exists(
            session,
            Groups,
            id=group_id,
        )
        assert group.title == expected_title
        assert group.created_by == expected_created_by
        return group

    @staticmethod
    async def assert_group_not_exists(
        session: AsyncSession,
        group_id: UUID,
    ):
        """Проверяет, что группы нет в БД"""
        await DatabaseAssertions.assert_not_exists(session, Groups, id=group_id)

    @staticmethod
    async def assert_member_in_group(
        session: AsyncSession,
        group_id: UUID,
        user_id: UUID,
    ):
        """Проверяет, что пользователь является участником группы"""
        member = await DatabaseAssertions.assert_exists(
            session,
            GroupMembers,
            group_id=group_id,
            user_id=user_id,
        )
        return member

    @staticmethod
    async def assert_last_message(
        session: AsyncSession,
        group_id: UUID,
        last_message_id: UUID,
    ):
        """Проверяет, последнее сообщение в группе по его id"""
        group = await DatabaseAssertions.assert_exists(session, Groups, id=group_id)
        assert group.last_message_id == last_message_id

    @staticmethod
    async def assert_no_last_message(session: AsyncSession, group_id: UUID):
        """Проверяет, что у группы нет последнего сообщения"""
        group = await DatabaseAssertions.assert_exists(session, Groups, id=group_id)
        assert group.last_message_id is None

    @staticmethod
    async def assert_group_updated(
        session: AsyncSession,
        group_id: UUID,
        expected_title: str | None = None,
        expected_description: str | None = None,
        expected_is_private: bool | None = None,
    ):
        """Проверяет, что поля группы обновились"""
        group = await DatabaseAssertions.assert_exists(session, Groups, id=group_id)

        if expected_title is not None:
            assert group.title == expected_title
        if expected_description is not None:
            assert group.description == expected_description
        if expected_is_private is not None:
            assert group.is_private == expected_is_private

        return group

    @staticmethod
    async def assert_group_avatar_url(
        session: AsyncSession,
        group_id: UUID,
        expected_url: str | None,
    ):
        """Проверяет URL авы группы (None если авы нет)"""
        group = await DatabaseAssertions.assert_exists(session, Groups, id=group_id)
        assert group.avatar_url == expected_url
        return group

    @staticmethod
    async def assert_member_role(
        session: AsyncSession,
        group_id: UUID,
        user_id: UUID,
        expected_role: GroupMemberRole,
    ):
        """Проверяет роль участника группы"""
        member = await DatabaseAssertions.assert_exists(
            session,
            GroupMembers,
            group_id=group_id,
            user_id=user_id,
        )
        assert (
            member.role == expected_role
        ), f"Expected role {expected_role}, got {member.role}"
        return member

    @staticmethod
    async def assert_member_not_in_group(
        session: AsyncSession,
        group_id: UUID,
        user_id: UUID,
    ):
        """Проверяет, что пользователь НЕ является участником группы"""
        await DatabaseAssertions.assert_not_exists(
            session,
            GroupMembers,
            group_id=group_id,
            user_id=user_id,
        )

    @staticmethod
    async def assert_group_last_message_is_system(
        session: AsyncSession,
        group_id: UUID,
        expected_content: str,
    ):
        """Проверяет, что последнее сообщение в группе — системное и содержит нужный текст"""

        group = await DatabaseAssertions.assert_exists(session, Groups, id=group_id)
        assert group.last_message_id is not None, "У группы нет last_message"
        message = await MessageDatabaseAssertions.assert_message_is_system(
            session,
            group.last_message_id,
            expected_content,
        )
        return message
