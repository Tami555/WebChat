import datetime
from uuid import UUID

from sqlalchemy import delete, select, func, desc, asc, update, tuple_
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Messages, MessageStatuses
from src.schemas.enums import MessageType


class ChatCRUD:
    """SQL-запросы (CRUD) для Чатов (диалоги и группы)"""

    @staticmethod
    def _messages_stmt(dialog_id: UUID | None, group_id: UUID | None):
        """Запрос сообщений чата со всеми нужными связями"""
        return (
            select(Messages)
            .where(
                Messages.dialog_id == dialog_id,
                Messages.group_id == group_id,
            )
            .options(
                joinedload(Messages.sender),
                joinedload(Messages.reply_message),
                joinedload(Messages.sticker),
            )
        )

    @staticmethod
    async def get_message_in_chat(
        message_id: UUID,
        session: AsyncSession,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
    ) -> Messages | None:
        """Получение сообщения, если оно принадлежит этому чату"""
        stmt = ChatCRUD._messages_stmt(dialog_id, group_id).where(
            Messages.id == message_id
        )
        return await session.scalar(stmt)

    @staticmethod
    async def get_messages_page(
        limit: int,
        session: AsyncSession,
        dialog_id: UUID | None = None,
        group_id: UUID | None = None,
        before: Messages | None = None,
        after: Messages | None = None,
        around: Messages | None = None,
    ) -> tuple[list[Messages], bool, bool]:
        """
        Страница сообщений чата с курсорной пагинацией

        Курсор - сообщение (before / after / around), без курсора возвращаются
        самые новые сообщения. Порядок сообщений в сортировке - (created_at, id),
        id нужен, чтобы сообщения с одинаковым временем не терялись между страницами

        Возвращает (сообщения от новых к старым, есть ли более старые, есть ли более новые)
        """
        position = tuple_(Messages.created_at, Messages.id)

        async def fetch(condition, newest_first: bool, count: int) -> list[Messages]:
            stmt = ChatCRUD._messages_stmt(dialog_id, group_id)
            if condition is not None:
                stmt = stmt.where(condition)
            order = desc if newest_first else asc
            stmt = stmt.order_by(order(Messages.created_at), order(Messages.id))
            return list((await session.scalars(stmt.limit(count))).all())

        def point(message: Messages):
            return tuple_(message.created_at, message.id)

        if before is not None:
            # сообщения старше курсора
            rows = await fetch(position < point(before), True, limit + 1)
            return rows[:limit], len(rows) > limit, True

        if after is not None:
            # сообщения новее курсора (читаем от старых к новым, отдаём от новых к старым)
            rows = await fetch(position > point(after), False, limit + 1)
            return list(reversed(rows[:limit])), True, len(rows) > limit

        if around is not None:
            # окно вокруг сообщения: половина старше, само сообщение, остальное новее
            count_before = limit // 2
            count_after = limit - count_before - 1
            older = await fetch(position < point(around), True, count_before + 1)
            newer = await fetch(position > point(around), False, count_after + 1)
            items = [*reversed(newer[:count_after]), around, *older[:count_before]]
            return items, len(older) > count_before, len(newer) > count_after

        # без курсора: самые новые сообщения
        rows = await fetch(None, True, limit + 1)
        return rows[:limit], len(rows) > limit, False

    @staticmethod
    async def get_chat_media(
        group_id: UUID,
        dialog_id: UUID,
        media_type: MessageType,
        page: int,
        limit: int,
        session: AsyncSession,
    ) -> tuple[list[str], int]:
        """Получение медиа (файлов) чата с пагинацией (items, total)"""

        base_stmt = select(Messages.file_url).where(
            Messages.group_id == group_id,
            Messages.dialog_id == dialog_id,
            Messages.type == media_type,
            Messages.file_url.isnot(None),
        )

        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = await session.scalar(count_stmt) or 0

        stmt = (
            base_stmt.order_by(Messages.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        result = await session.execute(stmt)
        items = list(result.scalars().all())

        return items, total
    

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
        message_ids: list[UUID] | None = None,
    ):
        """Отметить непрочитанные сообщения чата как прочитанные
        (все или только из message_ids)"""
        messages_filter = [
            Messages.dialog_id == dialog_id,
            Messages.group_id == group_id,
            Messages.sender_id != user_id,
        ]
        if message_ids is not None:
            messages_filter.append(Messages.id.in_(message_ids))
        stmt = (
            update(MessageStatuses)
            .where(
                MessageStatuses.user_id == user_id,
                MessageStatuses.is_read == False,
                MessageStatuses.message_id.in_(
                    select(Messages.id).where(*messages_filter)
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
