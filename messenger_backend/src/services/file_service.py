from uuid import UUID
from fastapi import UploadFile
from pathlib import Path

from src.core.config import get_settings
from src.schemas import UploadMessageFileRequest
from src.utils.files import (
    get_file_type_for_message,
    get_file_manager,
    is_image_file,
    FilePathHelper,
)
from src.exceptions import (
    NotCorrectMessageTypeForFileTypeError,
    InvalidAvatarFileError,
    FileSizeTooLargeError,
    InvalidGroupAvatarUrlError,
)


class FileService:
    """Сервис для работы с файлами"""

    settings = get_settings()

    @staticmethod
    async def check_avatar_size(avatar: UploadFile) -> bool:
        max_size = FileService.settings.files.avatar_max_size_mb
        content = await avatar.read()
        if len(content) > max_size * 1024 * 1024:
            raise FileSizeTooLargeError(max_size_mb=max_size)
        # Возвращаем курсор файла в начало
        await avatar.seek(0)
        return True

    @staticmethod
    def check_avatar_url_belongs_to_group(group_id: UUID, avatar_url: str) -> None:
        """Проверка, что url указывает на файл аватарки определенной группы"""
        path = Path(avatar_url)
        if path.parent != Path("avatars") / "groups" or not path.name.startswith(
            f"{group_id}_"
        ):
            raise InvalidGroupAvatarUrlError()

    @staticmethod
    async def upload_message_file(
        upload_data: UploadMessageFileRequest, upload_file: UploadFile, username: str
    ) -> str:
        """Проверка корректности и загрузка файла сообщения"""
        # Проверка на тип сообщения и тип файла
        real_file_type = get_file_type_for_message(upload_file.content_type)
        if real_file_type != upload_data.file_type:
            raise NotCorrectMessageTypeForFileTypeError(
                upload_data.file_type, upload_file.content_type
            )
        # Сохраняем файл
        file_manager = get_file_manager()
        file_path = FilePathHelper.generate_message_file_path(
            chat_id=upload_data.chat_id,
            file_type=upload_data.file_type,
            username=username,
            filename=upload_file.filename,
        )
        save_file_url = await file_manager.save_file(
            file_path=file_path,
            file=upload_file,
        )
        return save_file_url

    @staticmethod
    async def upload_group_avatar(
        group_id: UUID,
        avatar: UploadFile,
    ) -> str:
        """Загрузка аватарки группы"""
        if not is_image_file(avatar.content_type):
            raise InvalidAvatarFileError(avatar.content_type)

        await FileService.check_avatar_size(avatar)

        file_manager = get_file_manager()
        file_path = FilePathHelper.generate_group_avatar_path(
            group_id=group_id,
            filename=avatar.filename,
        )
        return await file_manager.save_file(file_path=file_path, file=avatar)

    @staticmethod
    async def upload_user_avatar(
        user_id: UUID,
        avatar: UploadFile,
    ) -> str:
        """Загрузка аватарки пользователя"""
        if not is_image_file(avatar.content_type):
            raise InvalidAvatarFileError(avatar.content_type)

        await FileService.check_avatar_size(avatar)

        file_manager = get_file_manager()
        file_path = FilePathHelper.generate_user_avatar_path(
            user_id=user_id,
            filename=avatar.filename,
        )
        return await file_manager.save_file(file_path=file_path, file=avatar)

    @staticmethod
    async def download_message_file(
        download_file_url: str | None,
    ) -> tuple[bytes, str, str]:
        """Скачивание файла сообщения (содержимое файла, content_type, имя_файла)"""
        file_manager = get_file_manager()
        return await file_manager.download_file(Path(download_file_url))

    @staticmethod
    async def delete_file(file_url: str | None) -> bool:
        """Удаление файла"""
        if not file_url:
            return False
        file_manager = get_file_manager()
        return await file_manager.delete_file(Path(file_url))

    @staticmethod
    async def delete_all_chat_files(chat_id: UUID) -> bool:
        """Удаляет директорию со всеми файлами чата"""
        file_manager = get_file_manager()
        dir_path = Path("user_files") / "chats" / str(chat_id)
        return await file_manager.delete_directory(dir_path)
