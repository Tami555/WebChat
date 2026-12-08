from pathlib import Path
from uuid import UUID
from fastapi import UploadFile

from src.services.files import common


class UserFileService:
    """
    Файловый сервис пользователей
    Файлы пользователей: аватарки (avatars/users/{user_id}_{filename})
    """

    AVATARS_DIR = Path("avatars") / "users"

    @staticmethod
    def generate_avatar_path(user_id: UUID, filename: str) -> Path:
        """Путь для аватарки пользователя"""
        return UserFileService.AVATARS_DIR / f"{user_id}_{filename}"

    @staticmethod
    async def save_avatar(user_id: UUID, avatar: UploadFile) -> str:
        """Проверить и сохранить файл аватарки пользователя"""
        await common.check_avatar_file(avatar)
        file_path = UserFileService.generate_avatar_path(user_id, avatar.filename)
        return await common.save_file(file_path, avatar)

    @staticmethod
    async def delete_avatar(avatar_url: str | None) -> bool:
        """Удалить файл аватарки пользователя"""
        return await common.delete_file(avatar_url)
