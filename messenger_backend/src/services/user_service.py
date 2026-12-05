from uuid import UUID
from typing import Iterable
from sqlalchemy.ext.asyncio import AsyncSession

from src.crud import UserCRUD
from src.exceptions import UserNotFoundError
from src.models import Users
from src.schemas import ShortUserResponse


class UserService:
    """Сервис для управления пользователями"""

    @staticmethod
    async def get_user_by_id(user_id: UUID, session: AsyncSession) -> Users:
        """Получение пользователя по id"""
        user = await UserCRUD.get_user_by_id(user_id, session)
        if user is None:
            raise UserNotFoundError()
        return user

    @staticmethod
    async def get_users_by_ids(
        users_ids: list[UUID], session: AsyncSession
    ) -> list[ShortUserResponse]:
        """Получение списка пользователей по id"""
        users = await UserCRUD.get_users_by_ids(users_ids, session)

        found_ids = {u.id for u in users}
        missing = [uid for uid in users_ids if uid not in found_ids]
        if missing:
            raise UserNotFoundError(user_ids=missing)

        users_response = []
        for user in users:
            users_response.append(ShortUserResponse.model_validate(user))

        return users_response

    @staticmethod
    async def get_user_ids_by_usernames(
        usernames: Iterable[str], session: AsyncSession
    ) -> list[UUID]:
        """Получение ID пользователей по их username"""
        if not usernames:
            return []
        return await UserCRUD.get_user_ids_by_usernames(usernames, session)

    @staticmethod
    async def check_users_exist(members: list[UUID], session: AsyncSession) -> None:
        """Проверка, что все пользователи существуют"""
        if not await UserCRUD.check_users_exist(session, members):
            raise UserNotFoundError()
