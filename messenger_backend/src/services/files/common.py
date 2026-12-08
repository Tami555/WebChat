import logging
from pathlib import Path
from fastapi import UploadFile

from src.core.config import get_settings
from src.core.storage import get_file_manager
from src.exceptions import InvalidAvatarFileError, FileSizeTooLargeError
from src.utils.files import is_image_file

logger = logging.getLogger(__name__)


async def check_avatar_file(avatar: UploadFile) -> None:
    """Проверка файла аватарки: это изображение и оно не больше допустимого размера"""
    if not is_image_file(avatar.content_type or ""):
        raise InvalidAvatarFileError(avatar.content_type)

    max_size = get_settings().files.avatar_max_size_mb
    content = await avatar.read()
    if len(content) > max_size * 1024 * 1024:
        raise FileSizeTooLargeError(max_size_mb=max_size)
    # Возвращаем курсор файла в начало
    await avatar.seek(0)


def is_inside_directory(file_url: str, directory: Path) -> bool:
    """
    Проверка, что путь файла лежит внутри директории (без выхода через '..' и
    без абсолютных путей). Нужна для путей, пришедших от клиента.
    """
    path = Path(file_url)
    if path.is_absolute() or ".." in path.parts:
        return False
    return path.parts[: len(directory.parts)] == directory.parts


async def save_file(file_path: Path, file: UploadFile) -> str:
    """Сохранить файл по пути, вернуть url сохраненного файла"""
    return await get_file_manager().save_file(file_path=file_path, file=file)


async def delete_file(file_url: str | None) -> bool:
    """Удалить файл (False, если url пустой или файла нет)"""
    if not file_url:
        return False
    return await get_file_manager().delete_file(Path(file_url))
