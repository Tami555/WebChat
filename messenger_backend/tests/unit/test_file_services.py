from pathlib import Path
from uuid import uuid4
import pytest

from src.exceptions import InvalidMessageFileUrlError, InvalidGroupAvatarUrlError
from src.schemas.enums import AvailableMediaType
from src.services.files import MessageFileService, GroupFileService, UserFileService


class TestMessageFileService:
    """Тесты файлового сервиса сообщений: пути, имена, типы, проверка принадлежности чату"""

    def test_chat_dir(self):
        """Тест: директория файлов чата - user_files/chats/{chat_id}"""
        chat_id = uuid4()

        assert MessageFileService.chat_dir(chat_id) == Path(
            "user_files", "chats", str(chat_id)
        )

    def test_generate_path_structure(self):
        """Тест: путь нового файла - user_files/chats/{chat_id}/{file_type}/{uuid}_{filename}"""
        chat_id = uuid4()

        path = MessageFileService.generate_path(
            chat_id, AvailableMediaType.IMAGE, "photo.png", "tanya"
        )

        # user_files/chats/{chat_id}/{file_type}/{uuid}_{filename}
        assert path.parts[:3] == ("user_files", "chats", str(chat_id))
        assert path.parts[3] == str(AvailableMediaType.IMAGE)
        assert path.name.endswith("_photo.png")

    def test_generate_path_is_unique(self):
        """Тест: для одного и того же файла каждый раз генерируется уникальный путь"""
        chat_id = uuid4()

        paths = {
            MessageFileService.generate_path(
                chat_id, AvailableMediaType.FILE, "a.txt", "tanya"
            )
            for _ in range(20)
        }

        assert len(paths) == 20

    @pytest.mark.parametrize(
        "stored, expected",
        [
            ("6f1c-uuid_photo.png", "photo.png"),
            ("6f1c-uuid_my_file_v2.txt", "my_file_v2.txt"),  # подчеркивания сохраняются
            ("plain.txt", "plain.txt"),  # без префикса
            ("user_files/chats/x/file/uuid_report.pdf", "report.pdf"),  # полный путь
        ],
    )
    def test_extract_filename(self, stored, expected):
        """Тест: исходное имя файла достаётся из пути (отрезается uuid-префикс, подчёркивания в имени сохраняются)"""
        assert MessageFileService.extract_filename(stored) == expected

    def test_generated_path_roundtrip_filename(self):
        """Тест: из сгенерированного пути извлекается то же имя файла, что было передано"""
        path = MessageFileService.generate_path(
            uuid4(), AvailableMediaType.FILE, "my_file_v2.txt", "tanya"
        )

        assert MessageFileService.extract_filename(path) == "my_file_v2.txt"

    @pytest.mark.parametrize(
        "file_url, expected",
        [
            ("photo.png", AvailableMediaType.IMAGE),
            ("a/b/clip.mp4", AvailableMediaType.IMAGE),
            ("voice.mp3", AvailableMediaType.VOICE),
            ("doc.pdf", AvailableMediaType.FILE),
            ("note.txt", AvailableMediaType.FILE),
            ("archive.zip", AvailableMediaType.FILE),
        ],
    )
    def test_get_message_type(self, file_url, expected):
        """Тест: тип сообщения определяется по расширению файла (image, voice, file)"""
        assert MessageFileService.get_message_type(file_url) == expected

    def test_get_message_type_unknown_extension_is_file(self):
        # неизвестное расширение -> application/octet-stream -> "file"
        """Тест: неизвестное расширение -> тип file"""
        assert MessageFileService.get_message_type("data.xyz") == AvailableMediaType.FILE

    def test_ensure_belongs_to_chat_ok(self):
        """Тест: файл из папки этого чата проходит проверку"""
        chat_id = uuid4()
        path = MessageFileService.generate_path(
            chat_id, AvailableMediaType.FILE, "a.txt", "tanya"
        )

        MessageFileService.ensure_belongs_to_chat(str(path), chat_id)

    def test_ensure_belongs_to_chat_other_chat(self):
        """Тест: файл из папки другого чата -> ошибка 400"""
        path = MessageFileService.generate_path(
            uuid4(), AvailableMediaType.FILE, "a.txt", "tanya"
        )

        with pytest.raises(InvalidMessageFileUrlError) as exc:
            MessageFileService.ensure_belongs_to_chat(str(path), uuid4())

        assert exc.value.status_code == 400

    @pytest.mark.parametrize(
        "file_url",
        ["/etc/passwd", "user_files/chats/../../.env", "", "avatars/groups/x.jpg"],
    )
    def test_ensure_belongs_to_chat_unsafe(self, file_url):
        """Тест: абсолютные пути, '..' и пути вне папки чатов отклоняются"""
        with pytest.raises(InvalidMessageFileUrlError):
            MessageFileService.ensure_belongs_to_chat(file_url, uuid4())

    async def test_delete_unused_ignores_foreign_files(self, monkeypatch):
        """Файл вне папки чата не удаляется (file_url приходит от клиента)"""
        from src.services.files import common

        calls = []

        async def fake_delete(file_url):
            calls.append(file_url)
            return True

        monkeypatch.setattr(common, "delete_file", fake_delete)

        await MessageFileService.delete_unused(uuid4(), "avatars/groups/x.jpg")
        await MessageFileService.delete_unused(uuid4(), "/etc/passwd")

        assert calls == []

    async def test_delete_unused_deletes_own_chat_file(self, monkeypatch):
        """Тест: неиспользованный файл из папки своего чата удаляется"""
        from src.services.files import common

        chat_id = uuid4()
        own = str(
            MessageFileService.generate_path(
                chat_id, AvailableMediaType.FILE, "a.txt", "tanya"
            )
        )
        calls = []

        async def fake_delete(file_url):
            calls.append(file_url)
            return True

        monkeypatch.setattr(common, "delete_file", fake_delete)

        await MessageFileService.delete_unused(chat_id, own)

        assert calls == [own]

    async def test_delete_unused_swallows_errors(self, monkeypatch):
        """Сбой удаления неиспользованного файла не должен ломать основную операцию"""
        from src.services.files import common

        chat_id = uuid4()
        own = str(
            MessageFileService.generate_path(
                chat_id, AvailableMediaType.FILE, "a.txt", "tanya"
            )
        )

        async def broken_delete(file_url):
            raise RuntimeError("disk error")

        monkeypatch.setattr(common, "delete_file", broken_delete)

        await MessageFileService.delete_unused(chat_id, own)  # не бросает


class TestGroupFileService:
    """Тесты файлового сервиса групп: путь и проверка принадлежности аватарки"""

    def test_generate_avatar_path(self):
        """Тест: путь аватарки - avatars/groups/{group_id}_{filename}"""
        group_id = uuid4()

        path = GroupFileService.generate_avatar_path(group_id, "ava.png")

        assert path == Path("avatars", "groups", f"{group_id}_ava.png")

    def test_avatar_belongs_to_group_ok(self):
        """Тест: аватарка этой группы проходит проверку"""
        group_id = uuid4()
        path = GroupFileService.generate_avatar_path(group_id, "ava.png")

        GroupFileService.ensure_avatar_belongs_to_group(group_id, str(path))

    @pytest.mark.parametrize(
        "avatar_url",
        [
            "avatars/groups/{other}_ava.png",  # аватарка другой группы
            "avatars/users/{group}_ava.png",  # папка аватарок пользователей
            "avatars/groups/../users/{group}_ava.png",  # выход через ..
            "avatars/groups/sub/{group}_ava.png",  # вложенная папка
            "/avatars/groups/{group}_ava.png",  # абсолютный путь
            "user_files/chats/{group}/file/x.txt",
            "",
        ],
    )
    def test_avatar_does_not_belong(self, avatar_url):
        """Тест: аватарка другой группы, чужая папка, '..', вложенные и абсолютные пути -> ошибка 422"""
        group_id = uuid4()
        avatar_url = avatar_url.format(group=group_id, other=uuid4())

        with pytest.raises(InvalidGroupAvatarUrlError) as exc:
            GroupFileService.ensure_avatar_belongs_to_group(group_id, avatar_url)

        assert exc.value.status_code == 422


class TestUserFileService:
    """Тесты файлового сервиса пользователей"""

    def test_generate_avatar_path(self):
        """Тест: путь аватарки пользователя - avatars/users/{user_id}_{filename}"""
        user_id = uuid4()

        assert UserFileService.generate_avatar_path(user_id, "me.jpg") == Path(
            "avatars", "users", f"{user_id}_me.jpg"
        )
