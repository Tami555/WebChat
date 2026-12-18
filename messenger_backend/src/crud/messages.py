import datetime
from uuid import UUID
from typing import Iterable

from sqlalchemy import select, delete, exists
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Messages, MessageStatuses


class MessageCRUD:
    """SQL-запросы (CRUD) для Сообщений"""

    @staticmethod
    async def get_message_by_id(
        message_id: UUID, session: AsyncSession
    ) -> Messages | None:
        """Получение сообщения по id"""
        stmt = select(Messages).where(Messages.id == message_id)
        res = await session.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def get_message_by_id_with_relationships(
        message_id: UUID, session: AsyncSession
    ) -> Messages | None:
        """Получение сообщения по id со связями"""
        stmt = (
            select(Messages)
            .where(Messages.id == message_id)
            .options(
                joinedload(Messages.sender),
                joinedload(Messages.sticker),
                joinedload(Messages.reply_message).joinedload(Messages.sender),
                joinedload(Messages.reply_message).joinedload(Messages.sticker),
            )
        )
        res = await session.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def create_message(message: Messages, session: AsyncSession) -> Messages:
        """Создание сообщения"""
        session.add(message)
        await session.commit()
        return message

    @staticmethod
    async def update_message(message: Messages, session: AsyncSession) -> Messages:
        """Обновление сообщения"""
        await session.commit()
        return message

    @staticmethod
    async def is_file_url_used(file_url: str, session: AsyncSession) -> bool:
        """Проверка, что файл уже прикреплен к какому-либо сообщению"""
        stmt = select(exists().where(Messages.file_url == file_url))
        return bool(await session.scalar(stmt))

    @staticmethod
    async def delete_message(message_id: UUID, session: AsyncSession) -> None:
        """Удаление сообщения (статусы чтения удаляются каскадом, у ответов на него
        и у последнего сообщения чата ссылка обнуляется)"""
        stmt = delete(Messages).where(Messages.id == message_id)
        await session.execute(stmt)
        await session.commit()

    @staticmethod
    async def create_message_statuses(
        message_id: UUID,
        read_users_ids: Iterable[UUID],
        not_read_users_ids: Iterable[UUID],
        read_at: datetime.datetime,
        session: AsyncSession,
    ) -> None:
        """Создание статусов чтения сообщения"""
        statuses = []
        for user_id in read_users_ids:
            statuses.append(
                MessageStatuses(
                    message_id=message_id,
                    user_id=user_id,
                    is_read=True,
                    read_at=read_at,
                )
            )
        for user_id in not_read_users_ids:
            statuses.append(
                MessageStatuses(
                    message_id=message_id, user_id=user_id, is_read=False, read_at=None
                )
            )
        if statuses:
            session.add_all(statuses)
            await session.commit()

    @staticmethod
    async def get_message_statuses(
        message_id: UUID, session: AsyncSession
    ) -> list[MessageStatuses]:
        """Получение статусов чтения сообщения по его id"""
        stmt = select(MessageStatuses).where(MessageStatuses.message_id == message_id)
        statuses = await session.scalars(stmt)
        return list(statuses)
