from abc import abstractmethod, ABC
from pathlib import Path
import shutil
from fastapi import UploadFile
import aiofiles

from src.core.config import get_settings
from src.exceptions import FilePathNotFoundError
from src.utils.files import get_content_type_by_extension


class FileManager(ABC):
    """ Хранилище файлов: сохранить, скачать, удалить"""

    @staticmethod
    @abstractmethod
    async def save_file(file_path: Path, file: UploadFile) -> str:
        """Сохраняет файл, возвращает путь (url) сохраненного файла"""
        raise NotImplementedError()

    @staticmethod
    @abstractmethod
    async def download_file(file_path: Path) -> tuple[bytes, str, str]:
        """Скачивает файл: (содержимое, content_type, имя файла в хранилище)"""
        raise NotImplementedError()

    @staticmethod
    @abstractmethod
    async def delete_file(file_path: Path) -> bool:
        """Удаляет файл"""
        raise NotImplementedError()

    @staticmethod
    @abstractmethod
    async def delete_directory(dir_path: Path) -> bool:
        """Удаляет директорию со всем содержимым"""
        raise NotImplementedError()


class LocalFileManager(FileManager):
    """Работа с файлами происходит на локальном диске"""

    @staticmethod
    def get_base_dir() -> Path:
        """Корневая директория хранилища (зависит от окружения)"""
        settings = get_settings()
        
        # src/core/storage/file_manager.py -> корень проекта
        project_root = Path(__file__).parent.parent.parent.parent
        return project_root / (
            "test_media" if settings.app.environment == "testing" else "media"
        )

    @staticmethod
    def _resolve(path: Path) -> Path:
        """
        Полный путь к файлу внутри хранилища
        Выход за пределы хранилища отклоняются
        """
        base_dir = LocalFileManager.get_base_dir().resolve()
        full_path = (base_dir / path).resolve()
        if not full_path.is_relative_to(base_dir):
            raise FilePathNotFoundError()
        return full_path

    @staticmethod
    async def save_file(file_path: Path, file: UploadFile) -> str:
        """Сохранение файла на локальный диск"""
        full_path = LocalFileManager._resolve(file_path)
        full_path.parent.mkdir(parents=True, exist_ok=True)

        # Сохраняем файл по 1 мб
        async with aiofiles.open(full_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                await f.write(chunk)
        return str(file_path)

    @staticmethod
    async def download_file(file_path: Path) -> tuple[bytes, str, str]:
        """Скачивание файла с локального диска"""
        full_path = LocalFileManager._resolve(file_path)
        if not full_path.is_file():
            raise FilePathNotFoundError()

        async with aiofiles.open(full_path, "rb") as f:
            content = await f.read()
        content_type = get_content_type_by_extension(full_path.suffix)
        return content, content_type, full_path.name

    @staticmethod
    async def delete_file(file_path: Path) -> bool:
        """Удаляет файл с локального диска"""
        full_path = LocalFileManager._resolve(file_path)
        if not full_path.is_file():
            return False
        full_path.unlink()
        return True

    @staticmethod
    async def delete_directory(dir_path: Path) -> bool:
        """Удаляет директорию с локального диска"""
        full_path = LocalFileManager._resolve(dir_path)
        if not full_path.is_dir():
            return False
        shutil.rmtree(full_path)
        return True


class S3FileManager(FileManager):
    """Работа с файлами в S3 хранилище"""

    # TODO: Реальная работа через S3
    @staticmethod
    async def save_file(file_path: Path, file: UploadFile) -> str:
        raise NotImplementedError("S3FileManager еще не реализован")

    @staticmethod
    async def download_file(file_path: Path) -> tuple[bytes, str, str]:
        raise NotImplementedError("S3FileManager еще не реализован")

    @staticmethod
    async def delete_file(file_path: Path) -> bool:
        raise NotImplementedError("S3FileManager еще не реализован")

    @staticmethod
    async def delete_directory(dir_path: Path) -> bool:
        raise NotImplementedError("S3FileManager еще не реализован")


def get_file_manager() -> type[FileManager]:
    """Фабрика для получения менеджера файлов (зависит от окружения)"""
    settings = get_settings()
    if settings.app.environment == "production":
        return S3FileManager
    return LocalFileManager
