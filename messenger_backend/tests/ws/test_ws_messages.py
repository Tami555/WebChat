"""ws-команды message_create / message_update"""

from datetime import datetime, timedelta
from uuid import UUID, uuid4
import pytest

from src.core.config import get_settings
from src.schemas.enums import ChatType, MessageType
from tests.fixtures.messages import create_message
from tests.helpers.assertions import (
    WsAssertions,
    MessageDatabaseAssertions,
    DialogDatabaseAssertions,
    GroupDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers.factories import FileFactory


def dialog_message(chat_id, content="Hello!", **extra) -> dict:
    return {
        "chat_id": str(chat_id),
        "chat_type": ChatType.DIALOGS,
        "message_type": "text",
        "content": content,
        **extra,
    }


def group_message(chat_id, content="Hello, group!", **extra) -> dict:
    return {**dialog_message(chat_id, content, **extra), "chat_type": ChatType.GROUP}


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
        assert event == {"chat_id": event.get("chat_id"), "chat_type": event.get("chat_type"), **data}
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
        await join(ws_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS)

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
        await join(ws_user_2, group_id, ChatType.GROUP)  # 2 в чате, 3 - нет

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
        FilesAssertions.assert_file_exists_and_delete(file_url, chat_id)

    async def test_file_of_another_chat_is_rejected_and_not_deleted(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Чужой файл нельзя прикрепить, и при ошибке он не удаляется"""
        other_chat = uuid4()
        foreign = f"user_files/chats/{other_chat}/file/uuid_secret.txt"
        self.write_file(foreign)

        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id, None, message_type="file", file_url=foreign
            ),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageFileUrlError")
        FilesAssertions.assert_file_exists_and_delete(foreign, other_chat)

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
        FilesAssertions.assert_chat_files_dir_exists_and_delete(chat_id)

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
        FilesAssertions.assert_file_exists_and_delete(file_url, chat_id)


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
        data["chat_type"] = ChatType.DIALOGS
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


class TestMessageDelete:
    """Тесты ws-команды message_delete"""

    async def test_delete_message_in_dialog(
        self,
        ws_user_1,
        ws_user_2,
        created_message_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: отправитель получает ack, собеседник - то же событием message_deleted"""
        message = created_message_in_dialog_1_2

        reply = await ws_user_1.request("message_delete", {"message_id": str(message.id)})

        data = WsAssertions.assert_ack(reply)
        assert data["message_id"] == str(message.id)
        assert data["chat_id"] == str(created_dialog_user1_user2.id)
        assert data["chat_type"] == ChatType.DIALOGS
        assert "deleted_at" in data
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_not_exists(session, message.id)
        # собеседник получает то же самое событием, отправитель - только ack
        assert WsAssertions.assert_event(ws_user_2.ws, "message_deleted") == data
        WsAssertions.assert_no_event(ws_user_1.ws, "message_deleted")

    async def test_delete_message_in_group_reaches_all_members(
        self,
        ws_user_1,
        ws_user_2,
        ws_user_3,
        created_message_in_group_1_2_3,
        created_group_user1_user2_user3,
    ):
        """Тест: удаление сообщения в группе видят все участники"""
        reply = await ws_user_1.request(
            "message_delete", {"message_id": str(created_message_in_group_1_2_3.id)}
        )

        data = WsAssertions.assert_ack(reply)
        assert data["chat_type"] == ChatType.GROUP
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "message_deleted")
            assert event["message_id"] == str(created_message_in_group_1_2_3.id)
            assert event["chat_id"] == str(created_group_user1_user2_user3.id)

    async def test_delete_message_when_others_are_offline(
        self, ws_user_1, created_message_in_dialog_1_2
    ):
        """Тест: собеседник не в сети - сообщение удаляется, ошибок нет"""
        reply = await ws_user_1.request(
            "message_delete", {"message_id": str(created_message_in_dialog_1_2.id)}
        )

        WsAssertions.assert_ack(reply)

    async def test_last_message_of_dialog_becomes_previous(
        self,
        ws_user_1,
        created_user_1,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: удалили последнее сообщение диалога -> последним становится предыдущее"""
        now = datetime.now()
        first = await create_message(
            test_db,
            created_user_1,
            dialog=created_dialog_user1_user2,
            created_at=now - timedelta(hours=2),
        )
        second = await create_message(
            test_db,
            created_user_1,
            dialog=created_dialog_user1_user2,
            created_at=now - timedelta(hours=1),
        )

        reply = await ws_user_1.request("message_delete", {"message_id": str(second.id)})

        WsAssertions.assert_ack(reply)
        async for session in test_db.create_session():
            await DialogDatabaseAssertions.assert_last_message(
                session, created_dialog_user1_user2.id, first.id
            )

    async def test_last_message_of_group_is_cleared_when_chat_becomes_empty(
        self,
        ws_user_1,
        created_message_in_group_1_2_3,
        created_group_user1_user2_user3,
        test_db,
    ):
        """Тест: удалили единственное сообщение группы -> у группы нет последнего сообщения"""
        await ws_user_1.request(
            "message_delete", {"message_id": str(created_message_in_group_1_2_3.id)}
        )

        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_no_last_message(
                session, created_group_user1_user2_user3.id
            )

    async def test_file_of_deleted_message_is_removed(
        self,
        ws_user_1,
        created_user_1,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: файл удалённого сообщения удаляется из хранилища"""
        chat_id = created_dialog_user1_user2.id
        file_url = FileFactory.create_stored_file(
            f"user_files/chats/{chat_id}/file/uuid_report.txt"
        )
        message = await create_message(
            test_db,
            created_user_1,
            dialog=created_dialog_user1_user2,
            content=None,
            message_type=MessageType.FILE,
            file_url=file_url,
        )

        reply = await ws_user_1.request("message_delete", {"message_id": str(message.id)})

        WsAssertions.assert_ack(reply)
        FilesAssertions.assert_file_not_exists(file_url)
        FilesAssertions.assert_chat_files_dir_exists_and_delete(chat_id)

    async def test_statuses_are_removed_with_message(
        self,
        ws_user_1,
        created_not_read_message_statuses_in_dialog_1_2,
        test_db,
    ):
        """Тест: статусы чтения удалённого сообщения удаляются"""
        message = created_not_read_message_statuses_in_dialog_1_2

        await ws_user_1.request("message_delete", {"message_id": str(message.id)})

        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_no_message_statuses(session, message.id)

    async def test_deleted_message_cannot_be_edited_or_deleted_again(
        self, ws_user_1, created_message_in_dialog_1_2
    ):
        """Тест: удалённое сообщение нельзя ни изменить, ни удалить повторно"""
        message_id = str(created_message_in_dialog_1_2.id)
        await ws_user_1.request("message_delete", {"message_id": message_id})

        update = await ws_user_1.request(
            "message_update", {"id": message_id, "content": "late edit"}
        )
        delete = await ws_user_1.request("message_delete", {"message_id": message_id})

        WsAssertions.assert_error(update, code="MessageNotFoundError")
        WsAssertions.assert_error(delete, code="MessageNotFoundError")

    async def test_not_the_author(
        self, ws_user_2, ws_user_1, created_message_in_dialog_1_2, test_db
    ):
        """Тест: чужое сообщение -> error UserCannotDeleteMessageError, событий нет, сообщение на месте"""
        message = created_message_in_dialog_1_2

        reply = await ws_user_2.request("message_delete", {"message_id": str(message.id)})

        WsAssertions.assert_error(reply, code="UserCannotDeleteMessageError")
        assert ws_user_1.ws.sent == []
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_message_exists(
                session, message.id, message.sender_id, message.content
            )

    async def test_message_not_found(self, ws_user_1):
        """Тест: несуществующее сообщение -> error MessageNotFoundError"""
        reply = await ws_user_1.request("message_delete", {"message_id": str(uuid4())})

        WsAssertions.assert_error(reply, code="MessageNotFoundError")

    async def test_delete_time_expired(
        self,
        ws_user_1,
        ws_user_2,
        created_user_1,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: время на удаление истекло -> error MessageDeleteTimeExpiredError, событий нет"""
        old = datetime.now() - get_settings().message.deletion_time - timedelta(minutes=1)
        message = await create_message(
            test_db, created_user_1, dialog=created_dialog_user1_user2, created_at=old
        )

        reply = await ws_user_1.request("message_delete", {"message_id": str(message.id)})

        WsAssertions.assert_error(reply, code="MessageDeleteTimeExpiredError")
        assert ws_user_2.ws.sent == []

    async def test_message_id_is_required(self, ws_user_1):
        """Тест: без message_id -> error ValidationError"""
        reply = await ws_user_1.request("message_delete", {})

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_message_id_must_be_uuid(self, ws_user_1):
        """Тест: message_id не UUID -> error ValidationError"""
        reply = await ws_user_1.request("message_delete", {"message_id": "123"})

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_frames_have_uniform_format(
        self, ws_user_1, ws_user_2, created_message_in_dialog_1_2
    ):
        """Тест: все кадры сценария (ack, событие, error) имеют единый формат"""
        message_id = str(created_message_in_dialog_1_2.id)

        await ws_user_1.send("message_delete", {"message_id": message_id})
        await ws_user_1.send("message_delete", {"message_id": message_id})  # ошибка

        WsAssertions.assert_all_frames_valid(ws_user_1.ws)
        WsAssertions.assert_all_frames_valid(ws_user_2.ws)


class TestMessageContentRules:
    """Тесты соответствия типа сообщения содержимому (ws-команда message_create)"""

    async def test_sticker_message_success(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2, created_sticker
    ):
        """Тест: стикер только со sticker_id создаётся и доходит до собеседника"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                None,
                message_type="sticker",
                sticker_id=str(created_sticker.id),
            ),
        )

        data = WsAssertions.assert_ack(reply)
        assert data["type"] == "sticker"
        assert data["content"] is None
        WsAssertions.assert_event(ws_user_2.ws, "message_created")

    async def test_sticker_with_content(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2, created_sticker
    ):
        """Тест: стикер с текстом -> error InvalidMessageContentError, собеседнику ничего не уходит"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                "Привет",
                message_type="sticker",
                sticker_id=str(created_sticker.id),
            ),
        )

        data = WsAssertions.assert_error(reply, code="InvalidMessageContentError")
        assert data["message"].endswith("нельзя указывать данные content")
        assert ws_user_2.ws.sent == []

    async def test_sticker_with_file_url(
        self, ws_user_1, created_dialog_user1_user2, created_sticker
    ):
        """Тест: стикер с файлом -> error InvalidMessageContentError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                None,
                message_type="sticker",
                sticker_id=str(created_sticker.id),
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.txt",
            ),
        )

        data = WsAssertions.assert_error(reply, code="InvalidMessageContentError")
        assert data["message"].endswith("нельзя указывать данные file_url")

    async def test_text_with_sticker(
        self, ws_user_1, created_dialog_user1_user2, created_sticker
    ):
        """Тест: текст со sticker_id -> error InvalidMessageContentError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id, sticker_id=str(created_sticker.id)
            ),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageContentError")

    async def test_text_with_unknown_sticker_is_not_internal_error(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Тест: текст с несуществующим sticker_id -> понятная ошибка, а не InternalError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(created_dialog_user1_user2.id, sticker_id=str(uuid4())),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageContentError")

    async def test_text_with_file_url(self, ws_user_1, created_dialog_user1_user2):
        """Тест: у текстового сообщения не может быть файла -> error InvalidMessageContentError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.txt",
            ),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageContentError")

    @pytest.mark.parametrize("message_type", ["image", "voice", "file"])
    async def test_media_with_sticker(
        self, ws_user_1, created_dialog_user1_user2, created_sticker, message_type
    ):
        """Тест: у сообщения с файлом не может быть sticker_id -> error InvalidMessageContentError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                None,
                message_type=message_type,
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.bin",
                sticker_id=str(created_sticker.id),
            ),
        )

        WsAssertions.assert_error(reply, code="InvalidMessageContentError")

    @pytest.mark.parametrize(
        "message_type, extension",
        [
            (MessageType.IMAGE, "png"),
            (MessageType.VOICE, "mp3"),
            (MessageType.FILE, "txt"),
        ],
    )
    async def test_media_with_caption(
        self, ws_user_1, created_dialog_user1_user2, message_type, extension
    ):
        """Тест: сообщение с файлом может содержать подпись"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id,
                "Подпись",
                message_type=message_type,
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/{message_type}/uuid_a.{extension}",
            ),
        )
        data = WsAssertions.assert_ack(reply)
        assert data["content"] == "Подпись"
        assert data["type"] == message_type

    async def test_system_message_cannot_be_created_by_user(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """Тест: системное сообщение от пользователя -> error SystemMessageCreationForbiddenError"""
        reply = await ws_user_1.request(
            "message_create",
            dialog_message(
                created_dialog_user1_user2.id, "Фальшивка", message_type="system"
            ),
        )

        WsAssertions.assert_error(reply, code="SystemMessageCreationForbiddenError")
        assert ws_user_2.ws.sent == []

    async def test_unused_file_is_removed_when_content_is_invalid(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Тест: файл, ни к чему не прикреплённый, при ошибке в сообщении удаляется"""
        file_url = FileFactory.create_stored_file(
            f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_orphan.txt"
        )

        reply = await ws_user_1.request(
            "message_create", dialog_message(created_dialog_user1_user2.id, file_url=file_url)
        )

        WsAssertions.assert_error(reply, code="InvalidMessageContentError")
        FileFactory.cleanup_test_messages_files(created_dialog_user1_user2.id)


class TestMessageFileUniqueness:
    """Тесты: один файл нельзя прикрепить к нескольким сообщениям"""

    @staticmethod
    def file_message(chat, file_url: str) -> dict:
        return dialog_message(chat.id, None, message_type="file", file_url=file_url)

    async def test_same_file_in_second_message(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2, test_db
    ):
        """Тест: тот же файл во втором сообщении -> error FileAlreadyAttachedError, файл остаётся"""
        chat = created_dialog_user1_user2
        file_url = FileFactory.create_stored_file(
            f"user_files/chats/{chat.id}/file/uuid_once.txt"
        )
        first = await ws_user_1.request("message_create", self.file_message(chat, file_url))
        WsAssertions.assert_ack(first)
        ws_user_2.ws.clear()

        second = await ws_user_1.request("message_create", self.file_message(chat, file_url))

        WsAssertions.assert_error(second, code="FileAlreadyAttachedError")
        assert ws_user_2.ws.sent == []
        # файл первого сообщения не пострадал
        FilesAssertions.assert_file_exists_and_delete(file_url, chat.id)
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_messages_count(
                session, 1, dialog_id=chat.id
            )

    async def test_other_participant_cannot_reuse_file(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """Тест: собеседник тоже не может прикрепить уже использованный файл"""
        chat = created_dialog_user1_user2
        file_url = FileFactory.create_stored_file(
            f"user_files/chats/{chat.id}/file/uuid_once.txt"
        )
        await ws_user_1.request("message_create", self.file_message(chat, file_url))

        reply = await ws_user_2.request("message_create", self.file_message(chat, file_url))

        WsAssertions.assert_error(reply, code="FileAlreadyAttachedError")
        FilesAssertions.assert_file_exists_and_delete(file_url, chat.id)

    async def test_attached_file_survives_other_validation_errors(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """
        Тест: если в сообщении с чужим (уже прикреплённым) файлом другая ошибка
        (здесь - файл у текстового сообщения), файл не удаляется
        """
        chat = created_dialog_user1_user2
        file_url = FileFactory.create_stored_file(
            f"user_files/chats/{chat.id}/file/uuid_attached.txt"
        )
        await ws_user_1.request("message_create", self.file_message(chat, file_url))

        reply = await ws_user_2.request(
            "message_create", dialog_message(chat.id, "text", file_url=file_url)
        )

        WsAssertions.assert_error(reply, code="InvalidMessageContentError")
        FilesAssertions.assert_file_exists_and_delete(file_url, chat.id)

    async def test_update_with_file_of_another_message(
        self,
        ws_user_1,
        created_user_1,
        created_dialog_user1_user2,
        created_message_in_dialog_1_2,
        test_db,
    ):
        """Тест: при редактировании нельзя подставить файл другого сообщения"""
        chat = created_dialog_user1_user2
        taken = FileFactory.create_stored_file(
            f"user_files/chats/{chat.id}/file/uuid_taken.txt"
        )
        await create_message(
            test_db,
            created_user_1,
            dialog=chat,
            content=None,
            message_type=MessageType.FILE,
            file_url=taken,
        )

        reply = await ws_user_1.request(
            "message_update",
            {"id": str(created_message_in_dialog_1_2.id), "file_url": taken},
        )

        WsAssertions.assert_error(reply, code="FileAlreadyAttachedError")
        FilesAssertions.assert_file_exists_and_delete(taken, chat.id)

    async def test_update_keeping_own_file(
        self, ws_user_1, created_user_1, created_dialog_user1_user2, test_db
    ):
        """Тест: собственный текущий файл при редактировании не считается конфликтом"""
        chat = created_dialog_user1_user2
        own = FileFactory.create_stored_file(f"user_files/chats/{chat.id}/file/uuid_own.txt")
        message = await create_message(
            test_db,
            created_user_1,
            dialog=chat,
            content="before",
            message_type=MessageType.FILE,
            file_url=own,
        )

        reply = await ws_user_1.request(
            "message_update", {"id": str(message.id), "file_url": own, "content": "after"}
        )

        assert WsAssertions.assert_ack(reply)["changes"] == {"content": "after"}
        FilesAssertions.assert_file_exists_and_delete(own, chat.id)
