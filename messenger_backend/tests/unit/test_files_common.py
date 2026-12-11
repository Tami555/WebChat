import io
from pathlib import Path
import pytest
from starlette.datastructures import Headers, UploadFile

from src.core.config import get_settings
from src.exceptions import InvalidAvatarFileError, FileSizeTooLargeError
from src.services.files import common


def make_upload(content: bytes, content_type: str, filename: str = "file.bin"):
    """UploadFile без запуска сервера"""
    return UploadFile(
        file=io.BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


class TestIsInsideDirectory:
    """Проверка, что путь от клиента лежит внутри нужной директории"""

    directory = Path("user_files") / "chats" / "chat-1"

    @pytest.mark.parametrize(
        "file_url",
        [
            "user_files/chats/chat-1/file/a.txt",
            "user_files/chats/chat-1/a.txt",
            "user_files/chats/chat-1/image/uuid_my_photo.png",
        ],
    )
    def test_inside(self, file_url):
        """Тест: путь внутри директории принимается"""
        assert common.is_inside_directory(file_url, self.directory) is True

    @pytest.mark.parametrize(
        "file_url",
        [
            "user_files/chats/chat-2/file/a.txt",  # другой чат
            "user_files/chats/chat-10/file/a.txt",  # похожее имя папки
            "user_files/chats/chat-1/../chat-2/a.txt",  # выход через ..
            "user_files/chats/../../.env",
            "/etc/passwd",  # абсолютный путь
            "/user_files/chats/chat-1/a.txt",  # абсолютный, даже если похож
            "avatars/groups/x.jpg",
            "",
        ],
    )
    def test_outside(self, file_url):
        """Тест: другой чат, похожее имя папки, '..' и абсолютные пути отклоняются"""
        assert common.is_inside_directory(file_url, self.directory) is False


class TestCheckAvatarFile:
    """Проверка файла аватарки: тип и размер"""

    async def test_valid_image_passes_and_cursor_is_reset(self):
        """Тест: корректное изображение проходит проверку, после неё файл читается с начала"""
        avatar = make_upload(b"\xff\xd8\xff", "image/jpeg", "a.jpg")

        await common.check_avatar_file(avatar)

        # после проверки файл можно прочитать целиком (курсор в начале)
        assert await avatar.read() == b"\xff\xd8\xff"

    @pytest.mark.parametrize("content_type", ["text/plain", "application/pdf", "audio/mpeg"])
    async def test_not_image(self, content_type):
        """Тест: не изображение -> ошибка 415 с указанием типа"""
        avatar = make_upload(b"data", content_type)

        with pytest.raises(InvalidAvatarFileError) as exc:
            await common.check_avatar_file(avatar)

        assert exc.value.status_code == 415
        assert content_type in exc.value.message

    async def test_too_large(self):
        """Тест: файл больше допустимого размера -> ошибка 413"""
        max_mb = get_settings().files.avatar_max_size_mb
        avatar = make_upload(b"\xff" * (max_mb * 1024 * 1024 + 1), "image/png")

        with pytest.raises(FileSizeTooLargeError) as exc:
            await common.check_avatar_file(avatar)

        assert exc.value.status_code == 413

    async def test_exactly_max_size_is_allowed(self):
        """Тест: файл ровно максимального размера допустим"""
        max_mb = get_settings().files.avatar_max_size_mb
        avatar = make_upload(b"\xff" * (max_mb * 1024 * 1024), "image/png")

        await common.check_avatar_file(avatar)


class TestDeleteFile:
    """Тесты общей функции удаления файла"""

    @pytest.mark.parametrize("file_url", [None, ""])
    async def test_empty_url_returns_false(self, file_url):
        """Тест: пустой url (None или пустая строка) -> False, ничего не удаляется"""
        assert await common.delete_file(file_url) is False
