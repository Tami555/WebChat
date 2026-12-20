"""ws-команда chat_messages_delete (удаление всех сообщений чата)"""

from uuid import uuid4
import pytest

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


def group_command(group) -> dict:
    return {"chat_id": str(group.id), "chat_type": ChatType.GROUP}


def dialog_command(dialog) -> dict:
    return {"chat_id": str(dialog.id), "chat_type": ChatType.DIALOGS}


class TestChatMessagesDeleteGroup:
    """Тесты очистки группы по ws (только админ)"""

    async def test_admin_clears_group(
        self,
        ws_user_1,
        ws_user_2,
        ws_user_3,
        created_multiple_messages_in_group_1_2_3,
        created_group_user1_user2_user3,
        test_db,
    ):
        """Тест: админ очищает группу, остальные участники получают событие chat_messages_deleted"""
        group = created_group_user1_user2_user3

        reply = await ws_user_1.request("chat_messages_delete", group_command(group))

        data = WsAssertions.assert_ack(reply)
        assert data == {
            "chat_id": str(group.id),
            "chat_type": ChatType.GROUP,
            "deleted_messages": 3,
        }
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_messages_count(
                session, 0, group_id=group.id
            )
            await GroupDatabaseAssertions.assert_no_last_message(session, group.id)
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "chat_messages_deleted")
            assert event == {**data, "deleted_by": ws_user_1.user.username}
        WsAssertions.assert_no_event(ws_user_1.ws, "chat_messages_deleted")

    async def test_non_creator_admin_can_clear_group(
        self, ws_user_1, ws_user_2, ws_user_3, group_with_roles
    ):
        """Тест: назначенный админ (не создатель) тоже может очистить группу"""
        reply = await ws_user_2.request(
            "chat_messages_delete", group_command(group_with_roles)
        )

        data = WsAssertions.assert_ack(reply)
        assert data["deleted_messages"] == 0
        event = WsAssertions.assert_event(ws_user_1.ws, "chat_messages_deleted")
        assert event["deleted_by"] == ws_user_2.user.username

    async def test_member_cannot_clear_group(
        self,
        ws_user_2,
        ws_user_1,
        created_multiple_messages_in_group_1_2_3,
        created_group_user1_user2_user3,
        test_db,
    ):
        """Тест: обычный участник -> error UserIsNotGroupAdminError, событий нет, сообщения на месте"""
        group = created_group_user1_user2_user3

        reply = await ws_user_2.request("chat_messages_delete", group_command(group))

        WsAssertions.assert_error(reply, code="UserIsNotGroupAdminError")
        assert ws_user_1.ws.sent == []
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_messages_count(
                session, 3, group_id=group.id
            )

    async def test_not_a_member_cannot_clear_group(
        self, ws_user_2, created_group_user1_user3
    ):
        """Тест: не участник группы -> error UserIsNotGroupAdminError"""
        reply = await ws_user_2.request(
            "chat_messages_delete", group_command(created_group_user1_user3)
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupAdminError")

    async def test_group_not_found(self, ws_user_1):
        """Тест: несуществующая группа -> error GroupNotFoundError"""
        reply = await ws_user_1.request(
            "chat_messages_delete", {"chat_id": str(uuid4()), "chat_type": ChatType.GROUP}
        )

        WsAssertions.assert_error(reply, code="GroupNotFoundError")


class TestChatMessagesDeleteDialog:
    """Тесты очистки диалога по ws (любой из двух собеседников)"""

    @pytest.mark.parametrize("first_is_sender", [True, False])
    async def test_interlocutor_clears_dialog(
        self,
        first_is_sender,
        ws_user_1,
        ws_user_2,
        created_multiple_messages_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: любой из собеседников очищает диалог, второй получает событие"""
        sender_client, receiver_client = (
            (ws_user_1, ws_user_2) if first_is_sender else (ws_user_2, ws_user_1)
        )

        reply = await sender_client.request(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )

        data = WsAssertions.assert_ack(reply)
        assert data["deleted_messages"] == 3
        assert data["chat_type"] == ChatType.DIALOGS
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_messages_count(
                session, 0, dialog_id=created_dialog_user1_user2.id
            )
            await DialogDatabaseAssertions.assert_no_last_message(
                session, created_dialog_user1_user2.id
            )
        event = WsAssertions.assert_event(receiver_client.ws, "chat_messages_deleted")
        assert event["deleted_by"] == sender_client.user.username

    async def test_not_an_interlocutor(
        self,
        ws_user_3,
        ws_user_1,
        created_multiple_messages_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: посторонний -> error UserIsNotDialogInterlocutorError, событий нет"""
        reply = await ws_user_3.request(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )

        WsAssertions.assert_error(reply, code="UserIsNotDialogInterlocutorError")
        assert ws_user_1.ws.sent == []
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_messages_count(
                session, 3, dialog_id=created_dialog_user1_user2.id
            )

    async def test_dialog_not_found(self, ws_user_1):
        """Тест: несуществующий диалог -> error DialogNotFoundError"""
        reply = await ws_user_1.request(
            "chat_messages_delete", {"chat_id": str(uuid4()), "chat_type": ChatType.DIALOGS}
        )

        WsAssertions.assert_error(reply, code="DialogNotFoundError")


class TestChatMessagesDeleteData:
    """Тесты того, что именно удаляется при очистке чата по ws"""

    async def test_empty_chat(self, ws_user_1, created_dialog_user1_user2):
        """Тест: очистка пустого чата -> ack с deleted_messages=0"""
        reply = await ws_user_1.request(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )

        assert WsAssertions.assert_ack(reply)["deleted_messages"] == 0

    async def test_files_are_removed(
        self, ws_user_1, created_user_1, created_dialog_user1_user2, test_db
    ):
        """Тест: все файлы чата удаляются из хранилища"""
        chat_id = created_dialog_user1_user2.id
        for name in ("first", "second"):
            file_url = FileFactory.create_stored_file(
                f"user_files/chats/{chat_id}/file/uuid_{name}.txt"
            )
            await create_message(
                test_db,
                created_user_1,
                dialog=created_dialog_user1_user2,
                content=None,
                message_type=MessageType.FILE,
                file_url=file_url,
            )

        reply = await ws_user_1.request(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )

        assert WsAssertions.assert_ack(reply)["deleted_messages"] == 2
        FilesAssertions.assert_chat_files_dir_not_exists(chat_id)

    async def test_other_chat_is_not_affected(
        self,
        ws_user_1,
        created_user_1,
        created_dialog_user1_user2,
        created_dialog_user1_user3,
        test_db,
    ):
        """Тест: сообщения и файлы другого чата остаются нетронутыми"""
        other_chat = created_dialog_user1_user3.id
        other_file = FileFactory.create_stored_file(
            f"user_files/chats/{other_chat}/file/uuid_keep.txt"
        )
        await create_message(test_db, created_user_1, dialog=created_dialog_user1_user2)
        await create_message(
            test_db,
            created_user_1,
            dialog=created_dialog_user1_user3,
            content=None,
            message_type=MessageType.FILE,
            file_url=other_file,
        )

        await ws_user_1.request(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )

        FilesAssertions.assert_file_exists_and_delete(other_file, other_chat)
        async for session in test_db.create_session():
            await MessageDatabaseAssertions.assert_messages_count(
                session, 1, dialog_id=created_dialog_user1_user3.id
            )

    async def test_chat_is_usable_after_clearing(
        self,
        ws_user_1,
        ws_user_2,
        created_multiple_messages_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: после очистки в чат можно снова писать, новое сообщение становится последним"""
        await ws_user_1.request(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )

        reply = await ws_user_1.request(
            "message_create",
            {
                "chat_id": str(created_dialog_user1_user2.id),
                "chat_type": ChatType.DIALOGS,
                "message_type": "text",
                "content": "New start",
            },
        )

        new_id = WsAssertions.assert_ack(reply)["id"]
        async for session in test_db.create_session():
            from uuid import UUID

            await DialogDatabaseAssertions.assert_last_message(
                session, created_dialog_user1_user2.id, UUID(new_id)
            )


class TestChatMessagesDeleteErrors:
    """Тесты ошибок валидации команды chat_messages_delete"""

    @pytest.mark.parametrize(
        "data",
        [
            {},  # нет данных
            {"chat_id": str(uuid4())},  # нет chat_type
            {"chat_type": ChatType.GROUP},  # нет chat_id
            {"chat_id": "123", "chat_type": ChatType.GROUP},  # chat_id не UUID
            {"chat_id": str(uuid4()), "chat_type": "channel"},  # неизвестный тип чата
        ],
    )
    async def test_invalid_data(self, ws_user_1, data):
        """Тест: невалидные данные -> error ValidationError"""
        reply = await ws_user_1.request("chat_messages_delete", data)

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_frames_have_uniform_format(
        self,
        ws_user_1,
        ws_user_2,
        created_multiple_messages_in_dialog_1_2,
        created_dialog_user1_user2,
    ):
        """Тест: все кадры сценария (ack, событие, error) имеют единый формат"""
        await ws_user_1.send(
            "chat_messages_delete", dialog_command(created_dialog_user1_user2)
        )
        await ws_user_1.send("chat_messages_delete", {})  # ошибка

        WsAssertions.assert_all_frames_valid(ws_user_1.ws)
        WsAssertions.assert_all_frames_valid(ws_user_2.ws)
