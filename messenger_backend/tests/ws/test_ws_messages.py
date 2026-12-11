"""ws-команды message_create / message_update"""

from datetime import datetime, timedelta
from uuid import UUID, uuid4
import pytest

from tests.helpers.assertions import (
    WsAssertions,
    MessageDatabaseAssertions,
    FilesAssertions,
)


def dialog_message(chat_id, content="Hello!", **extra) -> dict:
    return {
        "chat_id": str(chat_id),
        "chat_type": "dialog",
        "message_type": "text",
        "content": content,
        **extra,
    }


def group_message(chat_id, content="Hello, group!", **extra) -> dict:
    return {**dialog_message(chat_id, content, **extra), "chat_type": "group"}


async def join(client, chat_id, chat_type: str):
    reply = await client.request(
        "join_chat", {"chat_id": str(chat_id), "chat_type": chat_type}
    )
    WsAssertions.assert_ack(reply)


class TestMessageCreate:
    """Тесты ws-команды message_create"""

    async def test_create_message_in_dialog(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2, test_db
    ):
        """Тест: сообщение создаётся, отправитель получает ack, собеседник - то же сообщение событием message_created"""
        reply = await ws_user_1.request(
            "message_create", dialog_message(created_dialog_user1_user2.id, "Hi!")
        )
        print("наш запрос", dialog_message(created_dialog_user1_user2.id, "Hi!"))

        data = WsAssertions.assert_ack(reply)
        assert data["content"] == "Hi!"
        assert data["type"] == "text"
        assert data["sender"]["username"] == ws_user_1.user.username
        assert data["is_edited"] is False
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_exists(
                session, UUID(data["id"]), ws_user_1.user.id, "Hi!"
            )

        # собеседник получает то же сообщение событием, отправитель - только ack
        event = WsAssertions.assert_event(ws_user_2.ws, "message_created")
        assert event == data
        WsAssertions.assert_no_event(ws_user_1.ws, "message_created")

    async def test_create_message_in_group_reaches_all_members(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3
    ):
        """Тест: сообщение в группе получают все участники"""
        reply = await ws_user_1.request(
            "message_create", group_message(created_group_user1_user2_user3.id)
        )

        data = WsAssertions.assert_ack(reply)
        for client in (ws_user_2, ws_user_3):
            assert WsAssertions.assert_event(client.ws, "message_created")["id"] == data["id"]

    async def test_message_becomes_last_message_of_chat(
        self, ws_user_1, created_dialog_user1_user2, test_db
    ):
        """Тест: созданное сообщение становится последним сообщением чата"""
        from tests.helpers.assertions import DialogDatabaseAssertions

        reply = await ws_user_1.request(
            "message_create", dialog_message(created_dialog_user1_user2.id)
        )

        message_id = UUID(WsAssertions.assert_ack(reply)["id"])
        async for session in test_db.create_session():
            await DialogDatabaseAssertions.assert_last_message(
                session, created_dialog_user1_user2.id, message_id
            )

    async def test_reply_message(
        self, ws_user_1, created_message_in_dialog_1_2, created_dialog_user1_user2
    ):
        """Тест: сообщение-ответ содержит данные исходного сообщения"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                "Answer",
                reply_message_id=str(created_message_in_dialog_1_2.id),
            ),
        )

        data = WsAssertions.assert_ack(reply)
        assert data["reply_message"]["content"] == created_message_in_dialog_1_2.content


class TestMessageReadStatuses:
    """Тесты статусов прочтения сообщений"""

    async def test_recipient_outside_chat_gets_not_read_status(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2, test_db
    ):
        """Тест: получатель онлайн, но не в чате -> статус «не прочитано»"""
        reply = await ws_user_1.request(
            "message_create", dialog_message(created_dialog_user1_user2.id)
        )

        message_id = UUID(WsAssertions.assert_ack(reply)["id"])
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_status(
                session, message_id, ws_user_2.user.id, is_read=False
            )

    async def test_recipient_inside_chat_gets_read_status(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2, test_db
    ):
        """Тест: получатель сейчас в этом чате -> статус «прочитано»"""
        await join(ws_user_2, created_dialog_user1_user2.id, "dialog")

        reply = await ws_user_1.request(
            "message_create", dialog_message(created_dialog_user1_user2.id)
        )

        message_id = UUID(WsAssertions.assert_ack(reply)["id"])
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_status(
                session, message_id, ws_user_2.user.id, is_read=True
            )

    async def test_offline_recipient_gets_not_read_status(
        self, ws_user_1, created_user_2, created_dialog_user1_user2, test_db
    ):
        """Собеседник не подключен: сообщение сохраняется, статус "не прочитано" """
        reply = await ws_user_1.request(
            "message_create", dialog_message(created_dialog_user1_user2.id)
        )

        message_id = UUID(WsAssertions.assert_ack(reply)["id"])
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_status(
                session, message_id, created_user_2.id, is_read=False
            )

    async def test_group_statuses_depend_on_who_is_in_chat(
        self,
        ws_user_1,
        ws_user_2,
        ws_user_3,
        created_group_user1_user2_user3,
        test_db,
    ):
        """Тест: в группе прочитали только те, кто в чате; у отправителя статуса нет"""
        group_id = created_group_user1_user2_user3.id
        await join(ws_user_2, group_id, "group")  # 2 в чате, 3 - нет

        reply = await ws_user_1.request("message_create", group_message(group_id))

        message_id = UUID(WsAssertions.assert_ack(reply)["id"])
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_status(
                session, message_id, ws_user_2.user.id, is_read=True
            )
            await MessageDatabaseAssertions.assert_message_status(
                session, message_id, ws_user_3.user.id, is_read=False
            )
            # у отправителя статуса нет
            await MessageDatabaseAssertions.assert_no_message_status(
                session, message_id, ws_user_1.user.id
            )


class TestMessageCreateErrors:
    """Тесты ошибок при создании сообщения"""

    async def test_not_a_dialog_member(
        self, ws_user_1, ws_user_2, created_dialog_user1_user3
    ):
        """Тест: не участник диалога -> error, третьим лицам ничего не уходит"""
        reply = await ws_user_2.request(
            "message_create", dialog_message(created_dialog_user1_user3.id)
        )

        WsAssertions.assert_error(reply, code="UserIsNotDialogInterlocutorError")
        assert ws_user_1.ws.sent == []  # третьим лицам ничего не уходит

    async def test_not_a_group_member(self, ws_user_2, created_group_user1_user3):
        """Тест: не участник группы -> error UserIsNotGroupMemberError"""
        reply = await ws_user_2.request(
            "message_create", group_message(created_group_user1_user3.id)
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupMemberError")

    async def test_chat_not_found(self, ws_user_1):
        """Тест: несуществующий диалог -> error DialogNotFoundError"""
        reply = await ws_user_1.request("message_create", dialog_message(uuid4()))

        WsAssertions.assert_error(reply, code="DialogNotFoundError")

    async def test_text_without_content(self, ws_user_1, created_dialog_user1_user2):
        """Тест: текстовое сообщение без текста -> error MissedDataForMessageTypeError"""
        data = dialog_message(created_dialog_user1_user2.id)
        data.pop("content")

        reply = await ws_user_1.request("message_create", data)

        WsAssertions.assert_error(reply, code="MissedDataForMessageTypeError")

    async def test_file_message_without_file_url(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Тест: файловое сообщение без file_url -> error MissedDataForMessageTypeError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(created_dialog_user1_user2.id, message_type="file"),
        )

        WsAssertions.assert_error(reply, code="MissedDataForMessageTypeError")

    async def test_sticker_without_sticker_id(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Тест: стикер без sticker_id -> error MissedDataForMessageTypeError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(created_dialog_user1_user2.id, message_type="sticker"),
        )

        WsAssertions.assert_error(reply, code="MissedDataForMessageTypeError")

    async def test_reply_to_unknown_message(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Тест: ответ на несуществующее сообщение -> error MessageNotFoundError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id, reply_message_id=str(uuid4())
            ),
        )

        WsAssertions.assert_error(reply, code="MessageNotFoundError")

    async def test_invalid_message_type(self, ws_user_1, created_dialog_user1_user2):
        """Тест: неизвестный тип сообщения -> error ValidationError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(created_dialog_user1_user2.id, message_type="hologram"),
        )

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_failed_message_is_not_delivered(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """Тест: если сообщение не создалось, собеседник ничего не получает"""
        await ws_user_1.request(
            "message_create",
            dialog_message(created_dialog_user1_user2.id, reply_message_id=str(uuid4())),
        )

        assert ws_user_2.ws.sent == []


class TestMessageFiles:
    """Тесты сообщений с файлами (принадлежность файла чату, удаление неиспользованных файлов)"""

    @staticmethod
    def write_file(relative_path: str) -> None:
        """Создает реальный файл в тестовом хранилище"""
        from src.core.storage.file_manager import LocalFileManager

        path = LocalFileManager.get_base_dir() / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"data")

    async def test_file_message_with_own_chat_file(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """Тест: файл из папки своего чата прикрепляется, собеседник получает сообщение с file_url"""
        chat_id = created_dialog_user1_user2.id
        file_url = f"user_files/chats/{chat_id}/file/uuid_report.txt"
        self.write_file(file_url)

        reply = await ws_user_1.request(
            "message_create",
            dialog_message(chat_id, None, message_type="file", file_url=file_url),
        )

        data = WsAssertions.assert_ack(reply)
        assert data["file_url"] == file_url
        assert data["type"] == "file"
        assert WsAssertions.assert_event(ws_user_2.ws, "message_created")["file_url"] == file_url

    async def test_file_of_another_chat_is_rejected_and_not_deleted(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Чужой файл нельзя прикрепить, и при ошибке он не удаляется"""
        foreign = f"user_files/chats/{uuid4()}/file/uuid_secret.txt"
        self.write_file(foreign)

        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id, None, message_type="file", file_url=foreign
            ),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageFileUrlError")
        FilesAssertions.assert_file_exists(foreign)

    @pytest.mark.parametrize("file_url", ["/etc/passwd", "user_files/chats/../../.env"])
    async def test_unsafe_file_url(
        self, ws_user_1, created_dialog_user1_user2, file_url
    ):
        """Тест: абсолютный путь и '..' в file_url -> error InvalidMessageFileUrlError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id, None, message_type="file", file_url=file_url
            ),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageFileUrlError")

    async def test_uploaded_file_is_deleted_if_message_failed(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Файл загружен в чат, но сообщение не создалось - файл не должен остаться"""
        chat_id = created_dialog_user1_user2.id
        file_url = f"user_files/chats/{chat_id}/file/uuid_orphan.txt"
        self.write_file(file_url)

        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                chat_id,
                None,
                message_type="file",
                file_url=file_url,
                reply_message_id=str(uuid4()),  # из-за этого сообщение не создастся
            ),
        )

        WsAssertions.assert_error(reply, code="MessageNotFoundError")
        FilesAssertions.assert_file_not_exists(file_url)

    async def test_file_is_kept_if_sender_is_not_a_member(
        self, ws_user_2, created_dialog_user1_user3
    ):
        """Не участник чата не может удалить файл, подставив его путь"""
        chat_id = created_dialog_user1_user3.id
        file_url = f"user_files/chats/{chat_id}/file/uuid_victim.txt"
        self.write_file(file_url)

        reply = await ws_user_2.request(
            "message_create",
            dialog_message(chat_id, None, message_type="file", file_url=file_url),
        )

        WsAssertions.assert_error(reply, code="UserIsNotDialogInterlocutorError")
        FilesAssertions.assert_file_exists(file_url)


class TestMessageUpdate:
    """Тесты ws-команды message_update"""

    async def test_update_content(
        self,
        ws_user_1,
        ws_user_2,
        created_message_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: текст изменён, автор получает ack с changes, собеседник - то же событием message_updated"""
        message = created_message_in_dialog_1_2

        reply = await ws_user_1.request(
            "message_update", {"id": str(message.id), "content": "Edited"}
        )

        data = WsAssertions.assert_ack(reply)
        assert data == {
            "id": str(message.id),
            "chat_id": str(created_dialog_user1_user2.id),
            "changes": {"content": "Edited"},
        }
        async for session in test_db.create_session():
            updated = await MessageDatabaseAssertions.assert_message_exists(
                session, message.id, message.sender_id, "Edited"
            )
            assert updated.is_edited is True
        # собеседник получает те же изменения событием
        assert WsAssertions.assert_event(ws_user_2.ws, "message_updated") == data
        WsAssertions.assert_no_event(ws_user_1.ws, "message_updated")

    async def test_update_message_in_group(
        self, ws_user_1, ws_user_2, ws_user_3, created_message_in_group_1_2_3
    ):
        """Тест: изменение сообщения в группе получают все участники"""
        await ws_user_1.request(
            "message_update",
            {"id": str(created_message_in_group_1_2_3.id), "content": "Edited"},
        )

        for client in (ws_user_2, ws_user_3):
            WsAssertions.assert_event(client.ws, "message_updated")

    async def test_add_reply(
        self, ws_user_1, created_message_in_dialog_1_2, created_dialog_user1_user2, test_db
    ):
        """Тест: добавление ответа - в changes и реально сохраняется в БД"""
        from src.models import Messages
        from src.crud import MessageCRUD

        async with test_db.session_factory() as session:
            target = await MessageCRUD.create_message(
                Messages(
                    sender_id=created_message_in_dialog_1_2.sender_id,
                    dialog_id=created_dialog_user1_user2.id,
                    content="Reply target",
                ),
                session,
            )
        reply = await ws_user_1.request(
            "message_update",
            {
                "id": str(created_message_in_dialog_1_2.id),
                "reply_message_id": str(target.id),
            },
        )

        data = WsAssertions.assert_ack(reply)
        assert data["changes"] == {"reply_message_id": str(target.id)}
        # изменение должно реально сохраниться в БД
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_reply_to_message(
                session,
                created_message_in_dialog_1_2.id,
                target.id,
                created_message_in_dialog_1_2.content,
            )

    async def test_not_the_author(
        self, ws_user_2, ws_user_1, created_message_in_dialog_1_2
    ):
        """Тест: чужое сообщение -> error UserIsNotMessageSenderError, событий нет"""
        reply = await ws_user_2.request(
            "message_update",
            {"id": str(created_message_in_dialog_1_2.id), "content": "Hack"},
        )

        WsAssertions.assert_error(reply, code="UserIsNotMessageSenderError")
        assert ws_user_1.ws.sent == []

    async def test_message_not_found(self, ws_user_1):
        """Тест: несуществующее сообщение -> error MessageNotFoundError"""
        reply = await ws_user_1.request(
            "message_update", {"id": str(uuid4()), "content": "x"}
        )

        WsAssertions.assert_error(reply, code="MessageNotFoundError")

    async def test_nothing_to_update(self, ws_user_1, created_message_in_dialog_1_2):
        """Тест: только id без изменений -> error EmptyChangeMessageError"""
        reply = await ws_user_1.request(
            "message_update", {"id": str(created_message_in_dialog_1_2.id)}
        )

        WsAssertions.assert_error(reply, code="EmptyChangeMessageError")

    async def test_same_content_is_not_a_change(
        self, ws_user_1, ws_user_2, created_message_in_dialog_1_2
    ):
        """Тест: тот же текст не считается изменением -> error EmptyChangeMessageError, событий нет"""
        reply = await ws_user_1.request(
            "message_update",
            {
                "id": str(created_message_in_dialog_1_2.id),
                "content": created_message_in_dialog_1_2.content,
            },
        )

        WsAssertions.assert_error(reply, code="EmptyChangeMessageError")
        assert ws_user_2.ws.sent == []

    async def test_contradictory_update(self, ws_user_1, created_message_in_dialog_1_2):
        """Тест: новый текст и его удаление одновременно -> error ContradictoryMessageUpdateError"""
        reply = await ws_user_1.request(
            "message_update",
            {
                "id": str(created_message_in_dialog_1_2.id),
                "content": "new",
                "content_delete": True,
            },
        )

        WsAssertions.assert_error(reply, code="ContradictoryMessageUpdateError")

    async def test_message_cannot_become_empty(
        self, ws_user_1, created_message_in_dialog_1_2
    ):
        """Тест: удаление единственного текста -> error MessageBecomeEmptyError"""
        reply = await ws_user_1.request(
            "message_update",
            {"id": str(created_message_in_dialog_1_2.id), "content_delete": True},
        )

        WsAssertions.assert_error(reply, code="MessageBecomeEmptyError")

    async def test_file_of_another_chat(
        self, ws_user_1, created_message_in_dialog_1_2
    ):
        """Тест: файл из другого чата -> error InvalidMessageFileUrlError"""
        reply = await ws_user_1.request(
            "message_update",
            {
                "id": str(created_message_in_dialog_1_2.id),
                "file_url": f"user_files/chats/{uuid4()}/file/uuid_x.txt",
            },
        )

        WsAssertions.assert_error(reply, code="InvalidMessageFileUrlError")

    async def test_edit_time_expired(
        self, ws_user_1, created_user_1, created_dialog_user1_user2, test_db
    ):
        """Тест: время на редактирование истекло -> error MessageChangeTimeExpiredError"""
        from tests.fixtures.messages import create_message
        from src.core.config import get_settings

        old = datetime.now() - get_settings().message.editing_time - timedelta(minutes=1)
        message = await create_message(
            test_db, created_user_1, dialog=created_dialog_user1_user2, created_at=old
        )

        reply = await ws_user_1.request(
            "message_update", {"id": str(message.id), "content": "late"}
        )

        WsAssertions.assert_error(reply, code="MessageChangeTimeExpiredError")
