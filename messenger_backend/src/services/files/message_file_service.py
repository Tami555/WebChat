import logging
from pathlib import Path
from uuid import UUID, uuid4, uuid5
from fastapi import UploadFile

from src.core.storage import get_file_manager
from src.exceptions import (
    NotCorrectMessageTypeForFileTypeError,
    InvalidMessageFileUrlError,
)
from src.models import Users
from src.schemas import (
    UploadMessageFileRequest,
    DownloadMessageFileRequest,
    DownloadMessageFileResponse,
    FileURLResponse,
)
from src.schemas.enums import AvailableMediaType
from src.services.files import common
from src.utils.files import get_file_type_for_message, get_content_type_by_extension

logger = logging.getLogger(__name__)


class MessageFileService:
    """
    Файловый сервис сообщений
    Файлы сообщений (user_files/chats/{chat_id}/{file_type}/{uuid}_{filename})
    """

    CHATS_DIR = Path("user_files") / "chats"

    @staticmethod
    def chat_dir(chat_id: UUID) -> Path:
        """Директория всех файлов чата"""
        return MessageFileService.CHATS_DIR / str(chat_id)

    @staticmethod
    def generate_path(
        chat_id: UUID, file_type: AvailableMediaType, filename: str, username: str
    ) -> Path:
        """Путь для нового файла сообщения"""
        file_key = uuid5(uuid5(uuid4(), filename), username)
        return (
            MessageFileService.chat_dir(chat_id)
            / str(file_type)
            / f"{file_key}_{filename}"
        )

    @staticmethod
    def get_message_type(file_url: str ) -> AvailableMediaType:
        """Получить тип сообщения по пути файла"""
        suffix = Path(file_url).suffix
        message_type = get_file_type_for_message(get_content_type_by_extension(suffix))
        return message_type

    @staticmethod
    def extract_filename(file_path: str | Path) -> str:
        """Исходное имя файла из пути ({uuid}_{filename} -> filename)"""
        name = Path(file_path).name
        return name.split("_", 1)[1] if "_" in name else name

    @staticmethod
    def ensure_belongs_to_chat(file_url: str, chat_id: UUID) -> None:
        """Проверка, что файл лежит в папке именно этого чата"""
        if not common.is_inside_directory(file_url, MessageFileService.chat_dir(chat_id)):
            raise InvalidMessageFileUrlError()

    @staticmethod
    async def upload(
        data: UploadMessageFileRequest,
        file: UploadFile,
        user: Users,
    ) -> FileURLResponse:
        """Загрузка файла сообщения"""

        # Тип сообщения должен соответствовать типу файла
        real_file_type = get_file_type_for_message(file.content_type or "")
        if real_file_type != data.file_type:
            raise NotCorrectMessageTypeForFileTypeError(
                data.file_type, file.content_type
            )
        file_path = MessageFileService.generate_path(
            chat_id=data.chat_id,
            file_type=data.file_type,
            filename=file.filename,
            username=user.username,
        )
        file_url = await common.save_file(file_path, file)
        return FileURLResponse(file_url=file_url)

    @staticmethod
    async def download(
        data: DownloadMessageFileRequest
    ) -> DownloadMessageFileResponse:
        """Скачивание файла сообщения: (содержимое, content_type, имя)"""

        # Проверка, что файл принадлежит чату
        MessageFileService.ensure_belongs_to_chat(
            data.file_path, data.chat_id
        )
        content, content_type, stored_name = await get_file_manager().download_file(
            Path(data.file_path)
        )
        return DownloadMessageFileResponse(
            content=content,
            content_type=content_type,
            filename=MessageFileService.extract_filename(stored_name)
        )

    @staticmethod
    async def delete(file_url: str | None) -> bool:
        """Удалить файл сообщения"""
        return await common.delete_file(file_url)

    @staticmethod
    async def delete_unused(chat_id: UUID, file_url: str) -> None:
        """
        Удалить загруженный файл, если сообщение с ним не создалось.
        file_url приходит от клиента, поэтому удаляется только файл из папки
        этого же чата
        """
        if not common.is_inside_directory(file_url, MessageFileService.chat_dir(chat_id)):
            logger.warning("Файл вне папки чата не удален: %s", file_url)
            return
        try:
            if not await common.delete_file(file_url):
                logger.warning("Неиспользованный файл сообщения не найден: %s", file_url)
        except Exception:
            logger.exception("Не удалось удалить неиспользованный файл сообщения")

    @staticmethod
    async def delete_chat_files(chat_id: UUID) -> bool:
        """Удалить директорию со всеми файлами чата"""
        return await get_file_manager().delete_directory(
            MessageFileService.chat_dir(chat_id)
        )
