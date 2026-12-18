import io
from pathlib import Path
import pytest
from starlette.datastructures import Headers, UploadFile

from src.core.storage.file_manager import LocalFileManager
from src.exceptions import FilePathNotFoundError


@pytest.fixture
def storage(tmp_path, monkeypatch) -> Path:
    """Локальное хранилище во временной папке (боевые media/test_media не трогаем)"""
    monkeypatch.setattr(LocalFileManager, "get_base_dir", staticmethod(lambda: tmp_path))
    return tmp_path


def upload(content: bytes = b"hello", filename: str = "a.txt") -> UploadFile:
    return UploadFile(
        file=io.BytesIO(content),
        filename=filename,
        headers=Headers({"content-type": "text/plain"}),
    )


class TestSaveAndDownload:
    """Тесты сохранения и скачивания файлов в локальном хранилище"""

    async def test_save_creates_directories_and_returns_path(self, storage):
        """Тест: при сохранении создаются недостающие папки, возвращается путь файла"""
        result = await LocalFileManager.save_file(Path("a/b/c.txt"), upload(b"data"))

        assert result == str(Path("a/b/c.txt"))
        assert (storage / "a" / "b" / "c.txt").read_bytes() == b"data"

    async def test_download_returns_content_type_and_name(self, storage):
        """Тест: скачивание возвращает содержимое, content-type и имя файла"""
        await LocalFileManager.save_file(Path("dir/note.txt"), upload(b"note"))

        content, content_type, name = await LocalFileManager.download_file(
            Path("dir/note.txt")
        )

        assert content == b"note"
        assert content_type == "text/plain"
        assert name == "note.txt"

    async def test_large_file_is_saved_in_chunks(self, storage):
        """Тест: большой файл (несколько МБ) сохраняется целиком"""
        data = b"x" * (3 * 1024 * 1024 + 17)

        await LocalFileManager.save_file(Path("big.bin"), upload(data, "big.bin"))

        assert (storage / "big.bin").read_bytes() == data

    async def test_download_missing_file(self, storage):
        """Тест: скачивание несуществующего файла -> ошибка 404"""
        with pytest.raises(FilePathNotFoundError):
            await LocalFileManager.download_file(Path("nope.txt"))

    async def test_download_directory_is_not_a_file(self, storage):
        """Тест: путь к папке не считается файлом -> ошибка 404"""
        (storage / "folder").mkdir()

        with pytest.raises(FilePathNotFoundError):
            await LocalFileManager.download_file(Path("folder"))


class TestDelete:
    """Тесты удаления файлов и папок из локального хранилища"""

    async def test_delete_file(self, storage):
        """Тест: файл удаляется, возвращается True"""
        await LocalFileManager.save_file(Path("x.txt"), upload())

        assert await LocalFileManager.delete_file(Path("x.txt")) is True
        assert not (storage / "x.txt").exists()

    async def test_delete_missing_file_returns_false(self, storage):
        """Тест: удаление несуществующего файла -> False"""
        assert await LocalFileManager.delete_file(Path("missing.txt")) is False

    async def test_delete_directory_with_content(self, storage):
        """Тест: папка удаляется вместе со всем содержимым"""
        await LocalFileManager.save_file(Path("chat/image/1.txt"), upload())
        await LocalFileManager.save_file(Path("chat/file/2.txt"), upload())

        assert await LocalFileManager.delete_directory(Path("chat")) is True
        assert not (storage / "chat").exists()

    async def test_delete_missing_directory_returns_false(self, storage):
        """Тест: удаление несуществующей папки -> False"""
        assert await LocalFileManager.delete_directory(Path("missing")) is False


class TestPathTraversalProtection:
    """Пути вне хранилища (.., абсолютные) отклоняются во всех операциях"""

    bad_paths = [
        Path("../outside.txt"),
        Path("a/../../outside.txt"),
        Path("/etc/passwd"),
    ]

    @pytest.mark.parametrize("path", bad_paths)
    async def test_download(self, storage, path):
        """Тест: скачивание по пути вне хранилища ('..', абсолютный путь) отклоняется"""
        with pytest.raises(FilePathNotFoundError):
            await LocalFileManager.download_file(path)

    @pytest.mark.parametrize("path", bad_paths)
    async def test_save(self, storage, path):
        """Тест: сохранение по пути вне хранилища отклоняется, за пределы ничего не записывается"""
        with pytest.raises(FilePathNotFoundError):
            await LocalFileManager.save_file(path, upload())

        # за пределы хранилища ничего не записано
        assert not (storage.parent / "outside.txt").exists()

    @pytest.mark.parametrize("path", bad_paths)
    async def test_delete(self, storage, path):
        """Тест: удаление файла по пути вне хранилища отклоняется"""
        with pytest.raises(FilePathNotFoundError):
            await LocalFileManager.delete_file(path)

    @pytest.mark.parametrize("path", bad_paths)
    async def test_delete_directory(self, storage, path):
        """Тест: удаление папки по пути вне хранилища отклоняется"""
        with pytest.raises(FilePathNotFoundError):
            await LocalFileManager.delete_directory(path)

    async def test_outside_file_is_not_deleted(self, storage):
        """Тест: файл рядом с хранилищем не удаляется через '..'"""
        outside = storage.parent / f"{storage.name}_secret.txt"
        outside.write_text("secret")
        try:
            with pytest.raises(FilePathNotFoundError):
                await LocalFileManager.delete_file(Path(f"../{outside.name}"))
            assert outside.exists()
        finally:
            outside.unlink(missing_ok=True)
