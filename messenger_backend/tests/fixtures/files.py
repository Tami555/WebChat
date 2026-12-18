"""Временные файлы для тестов загрузки"""

import tempfile
from pathlib import Path
import pytest


def _make_temp_file(suffix: str, content: bytes) -> Path:
    """Создание временного файла"""
    with tempfile.NamedTemporaryFile(mode="wb", suffix=suffix, delete=False) as f:
        f.write(content)
        return Path(f.name)


@pytest.fixture
def test_text_file():
    """Временный текстовый файл"""
    file_path = _make_temp_file(".txt", b"Test file content for message")
    yield file_path
    file_path.unlink(missing_ok=True)


@pytest.fixture
def test_image_file():
    """Временный image-файл (заглушечный jpg)"""
    file_path = _make_temp_file(".jpg", b"\xff\xd8\xff\xdb\x00\x00\x00\x00\xff\xd9")
    yield file_path
    file_path.unlink(missing_ok=True)


@pytest.fixture
def test_audio_file():
    """Временный audio-файл (заглушечный mp3)"""
    file_path = _make_temp_file(".mp3", b"\xff\xfb\x90\x00\x00\x00\x00\x00")
    yield file_path
    file_path.unlink(missing_ok=True)


@pytest.fixture
def test_large_image_file():
    """Временный image-файл больше допустимого размера аватарки"""
    from src.core.config import get_settings

    max_size_mb = get_settings().files.avatar_max_size_mb
    file_path = _make_temp_file(".jpg", b"\xff" * ((max_size_mb + 1) * 1024 * 1024))
    yield file_path
    file_path.unlink(missing_ok=True)
