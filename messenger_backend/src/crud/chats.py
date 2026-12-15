import datetime
from uuid import UUID

from sqlalchemy import delete, select, func, desc, update
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Messages, MessageStatuses


class ChatCRUD:
    """SQL-запросы (CRUD) для Чатов (диалоги и группы)"""

    @staticmethod
    async def get_messages_by_chat(
        page: int,
        limit: int,
        session: AsyncSession,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ) -> list[Messages]:
        """Получение сообщений чатов с пагинацией"""
        stmt = (
            select(Messages)
            .where(
                Messages.dialog_id == dialog_id,
                Messages.group_id == group_id
            )
            .options(
                joinedload(Messages.sender),
                joinedload(Messages.reply_message),
                joinedload(Messages.sticker),
            )
            .limit(limit * page)
            .order_by(desc(Messages.created_at))
            .offset((page - 1) * limit)
        )
        messages = await session.scalars(stmt)
        return list(messages.all())

    @staticmethod
    async def get_last_message_by_chat(
        session: AsyncSession,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ) -> Messages | None:
        """Получение последнего (самого нового) сообщения чата"""
        stmt = (
            select(Messages)
            .where(
                Messages.dialog_id == dialog_id,
                Messages.group_id == group_id,
            )
            .order_by(desc(Messages.created_at))
            .limit(1)
        )
        return await session.scalar(stmt)

    @staticmethod
    async def unread_count_message_by_chat(
        session: AsyncSession,
        user_id: UUID,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ) -> int:
        """Количество непрочитанных сообщений в чате"""
        stmt = (
            select(func.count())
            .select_from(Messages)
            .where(
                Messages.dialog_id == dialog_id,
                Messages.group_id == group_id,
                Messages.sender_id != user_id
            )
            .join(MessageStatuses, MessageStatuses.message_id == Messages.id)
            .where(MessageStatuses.user_id == user_id, MessageStatuses.is_read == False)
        )
        count_messages = await session.execute(stmt)
        return count_messages.scalar() or 0

    @staticmethod
    async def mark_messages_as_read_by_chat(
        user_id: UUID,
        session: AsyncSession,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ):
        """Отметить все непрочитанные сообщения в чате как прочитанные"""
        stmt = (
            update(MessageStatuses)
            .where(
                MessageStatuses.user_id == user_id,
                MessageStatuses.is_read == False,
                MessageStatuses.message_id.in_(
                    select(Messages.id).where(
                        Messages.dialog_id == dialog_id,
                        Messages.group_id == group_id,
                        Messages.sender_id != user_id,
                    )
                ),
            )
            .values(is_read=True, read_at=datetime.datetime.now())
        )
        await session.execute(stmt)
        await session.commit()

    @staticmethod
    async def delete_messages_by_chat(
        session: AsyncSession,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ) -> int:
        """Удаление всех сообщений в чате. Возвращает количество удаленных сообщений"""
        stmt = delete(Messages).where(
            Messages.group_id == group_id,
            Messages.dialog_id == dialog_id,
        )
        result = await session.execute(stmt)
        await session.commit()
        return result.rowcount
