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
        assert get_file_type_for_message(content_type) == expected

    @pytest.mark.parametrize("content_type", ["", "unknown/type", "model/gltf"])
    def test_unknown_types_return_none(self, content_type):
        assert get_file_type_for_message(content_type) is None


class TestIsImageFile:
    @pytest.mark.parametrize("content_type", ["image/jpeg", "IMAGE/PNG", " image/gif "])
    def test_images(self, content_type):
        assert is_image_file(content_type) is True

    @pytest.mark.parametrize("content_type", ["text/plain", "video/mp4", "", "imagex/jpeg"])
    def test_not_images(self, content_type):
        assert is_image_file(content_type) is False


class TestGetContentTypeByExtension:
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
        assert get_content_type_by_extension(extension) == expected

    def test_unknown_extension(self):
        assert get_content_type_by_extension(".xyz") == "application/octet-stream"
        assert get_content_type_by_extension("") == "application/octet-stream"
