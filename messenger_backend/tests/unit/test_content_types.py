import pytest

from src.schemas.enums import AvailableMediaType
from src.utils.files import (
    get_file_type_for_message,
    is_image_file,
    get_content_type_by_extension,
)


class TestGetFileTypeForMessage:
    """Определение типа сообщения по content-type файла"""

    @pytest.mark.parametrize(
        "content_type, expected",
        [
            ("image/jpeg", AvailableMediaType.IMAGE),
            ("image/png", AvailableMediaType.IMAGE),
            ("video/mp4", AvailableMediaType.IMAGE),
            ("audio/mpeg", AvailableMediaType.VOICE),
            ("text/plain", AvailableMediaType.FILE),
            ("application/pdf", AvailableMediaType.FILE),
            ("font/woff", AvailableMediaType.FILE),
            ("  image/gif  ", AvailableMediaType.IMAGE),  # пробелы по краям
        ],
    )
    def test_known_types(self, content_type, expected):
        """Тест: тип файла определяется по content-type (image/video -> image, audio -> voice, text/application/font -> file)"""
        assert get_file_type_for_message(content_type) == expected

    @pytest.mark.parametrize("content_type", ["", "unknown/type", "model/gltf"])
    def test_unknown_types_return_none(self, content_type):
        """Тест: неизвестный или пустой content-type -> None"""
        assert get_file_type_for_message(content_type) is None


class TestIsImageFile:
    """Тесты проверки, что файл является изображением"""

    @pytest.mark.parametrize("content_type", ["image/jpeg", "IMAGE/PNG", " image/gif "])
    def test_images(self, content_type):
        """Тест: image/* (в любом регистре и с пробелами) -> изображение"""
        assert is_image_file(content_type) is True

    @pytest.mark.parametrize("content_type", ["text/plain", "video/mp4", "", "imagex/jpeg"])
    def test_not_images(self, content_type):
        """Тест: не image/* (text, video, пустая строка, похожий префикс) -> не изображение"""
        assert is_image_file(content_type) is False


class TestGetContentTypeByExtension:
    """Тесты определения content-type по расширению файла"""

    @pytest.mark.parametrize(
        "extension, expected",
        [
            (".txt", "text/plain"),
            (".jpg", "image/jpeg"),
            (".JPG", "image/jpeg"),  # регистр не важен
            (".mp3", "audio/mpeg"),
            (".pdf", "application/pdf"),
        ],
    )
    def test_known_extensions(self, extension, expected):
        """Тест: известные расширения (регистр не важен) дают правильный content-type"""
        assert get_content_type_by_extension(extension) == expected

    def test_unknown_extension(self):
        """Тест: неизвестное или пустое расширение -> application/octet-stream"""
        assert get_content_type_by_extension(".xyz") == "application/octet-stream"
        assert get_content_type_by_extension("") == "application/octet-stream"
