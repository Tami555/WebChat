from pathlib import Path
from uuid import UUID
from fastapi import UploadFile

from src.exceptions import InvalidGroupAvatarUrlError
from src.services.files import common


class GroupFileService:
    """
    Файловый сервис групповых чатов
    Файлы групп: аватарки (avatars/groups/{group_id}_{filename})
    """

    AVATARS_DIR = Path("avatars") / "groups"

    @staticmethod
    def generate_avatar_path(group_id: UUID, filename: str) -> Path:
        """Путь для аватарки группы"""
        return GroupFileService.AVATARS_DIR / f"{group_id}_{filename}"

    @staticmethod
    def ensure_avatar_belongs_to_group(group_id: UUID, avatar_url: str) -> None:
        """Проверка, что url указывает на файл аватарки именно этой группы"""
        path = Path(avatar_url)
        if path.parent != GroupFileService.AVATARS_DIR or not path.name.startswith(
            f"{group_id}_"
        ):
            raise InvalidGroupAvatarUrlError()

    @staticmethod
    async def save_avatar(group_id: UUID, avatar: UploadFile) -> str:
        """Проверить и сохранить файл аватарки (без проверки прав и привязки к группе)"""
        await common.check_avatar_file(avatar)
        file_path = GroupFileService.generate_avatar_path(group_id, avatar.filename)
        return await common.save_file(file_path, avatar)

    @staticmethod
    async def delete_avatar(avatar_url: str | None) -> bool:
        """Удалить файл аватарки группы"""
        return await common.delete_file(avatar_url)
