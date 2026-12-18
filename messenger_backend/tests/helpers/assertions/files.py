from pathlib import Path
from uuid import UUID

from tests.helpers.factories import FileFactory


class FilesAssertions:
    """Проверки Файлов"""

    @staticmethod
    def assert_file_exists(file_path: str):
        """Проверка, что файл существует"""
        base_path = Path(__file__).parent.parent.parent.parent / "test_media"
        assert (base_path / file_path).exists()

    @staticmethod
    def assert_file_not_exists(file_path: str):
        """Проверка, что файла не существует"""
        base_path = Path(__file__).parent.parent.parent.parent / "test_media"
        assert (base_path / file_path).exists() is False

    @staticmethod
    def assert_file_exists_and_delete(file_path: str, chat_id: UUID):
        """Проверка, что файл существует и последующее его удаление"""
        FilesAssertions.assert_file_exists(file_path)
        FileFactory.cleanup_test_messages_files(chat_id)

    @staticmethod
    def assert_chat_files_dir_not_exists(chat_id: UUID):
        """Проверка, что директории с файлами чата нет"""
        base_path = Path(__file__).parent.parent.parent.parent / "test_media"
        assert not (base_path / "user_files" / "chats" / str(chat_id)).exists()

    @staticmethod
    def assert_chat_files_dir_exists_and_delete(chat_id: UUID):
        """Проверка, что директории с файлами чата существует и последующее ее удаление"""
        base_path = Path(__file__).parent.parent.parent.parent / "test_media"
        assert (base_path / "user_files" / "chats" / str(chat_id)).exists()
        FileFactory.cleanup_test_messages_files(chat_id)

    @staticmethod
    def assert_group_avatar_exists_and_delete(file_path: str, group_id: UUID):
        """Проверка, что аватарка группы существует и последующее ее удаление"""
        FilesAssertions.assert_file_exists(file_path)
        FileFactory.cleanup_group_avatar(group_id)
