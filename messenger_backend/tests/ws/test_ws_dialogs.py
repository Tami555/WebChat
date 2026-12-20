"""ws-команда dialog_delete (удаление диалога)"""

from uuid import uuid4
import pytest

from src.models import Dialogs
from src.schemas.enums import ChatType, MessageType
from tests.fixtures.messages import create_message
from tests.helpers.assertions import (
    WsAssertions,
    DatabaseAssertions,
    MessageDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers.factories import FileFactory


class TestDialogDelete:
    """Тесты ws-команды dialog_delete"""

    @pytest.mark.parametrize("first_is_deleter", [True, False])
    async def test_interlocutor_deletes_dialog(
        self,
        first_is_deleter,
        ws_user_1,
        ws_user_2,
        created_multiple_messages_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: любой из собеседников удаляет диалог, второй получает событие dialog_deleted"""
        deleter, other = (
            (ws_user_1, ws_user_2) if first_is_deleter else (ws_user_2, ws_user_1)
        )
        dialog_id = created_dialog_user1_user2.id

        reply = await deleter.request("dialog_delete", {"dialog_id": str(dialog_id)})

        data = WsAssertions.assert_ack(reply)
        assert data == {"dialog_id": str(dialog_id), "deleted_messages": 3}
        async for session in test_db.create_session():
            await DatabaseAssertions.assert_not_exists(session, Dialogs, id=dialog_id)
            await MessageDatabaseAssertions.assert_messages_count(
                session, 0, dialog_id=dialog_id
            )
        event = WsAssertions.assert_event(other.ws, "dialog_deleted")
        assert event == {
            "dialog_id": str(dialog_id),
            "deleted_by": deleter.user.username,
        }
        WsAssertions.assert_no_event(deleter.ws, "dialog_deleted")

    async def test_other_interlocutor_is_offline(
        self, ws_user_1, created_dialog_user1_user2, test_db
    ):
        """Тест: собеседник не в сети - диалог удаляется, ошибок нет"""
        reply = await ws_user_1.request(
            "dialog_delete", {"dialog_id": str(created_dialog_user1_user2.id)}
        )

        assert WsAssertions.assert_ack(reply)["deleted_messages"] == 0
        async for session in test_db.create_session():
            await DatabaseAssertions.assert_not_exists(
                session, Dialogs, id=created_dialog_user1_user2.id
            )

    async def test_files_are_removed(
        self, ws_user_1, created_user_1, created_dialog_user1_user2, test_db
    ):
        """Тест: все файлы диалога удаляются из хранилища"""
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

        reply = await ws_user_1.request("dialog_delete", {"dialog_id": str(chat_id)})

        assert WsAssertions.assert_ack(reply)["deleted_messages"] == 2
        FilesAssertions.assert_chat_files_dir_not_exists(chat_id)

    async def test_other_dialog_is_not_affected(
        self,
        ws_user_1,
        created_user_1,
        created_dialog_user1_user2,
        created_dialog_user1_user3,
        test_db,
    ):
        """Тест: другой диалог пользователя остаётся нетронутым"""
        await create_message(test_db, created_user_1, dialog=created_dialog_user1_user2)
        await create_message(test_db, created_user_1, dialog=created_dialog_user1_user3)

        await ws_user_1.request(
            "dialog_delete", {"dialog_id": str(created_dialog_user1_user2.id)}
        )

        async for session in test_db.create_session():
            await DatabaseAssertions.assert_exists(
                session, Dialogs, id=created_dialog_user1_user3.id
            )
            await MessageDatabaseAssertions.assert_messages_count(
                session, 1, dialog_id=created_dialog_user1_user3.id
            )

    async def test_cannot_write_to_deleted_dialog(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Тест: в удалённый диалог нельзя написать -> error DialogNotFoundError"""
        dialog_id = str(created_dialog_user1_user2.id)
        await ws_user_1.request("dialog_delete", {"dialog_id": dialog_id})

        reply = await ws_user_1.request(
            "message_create",
            {
                "chat_id": dialog_id,
                "chat_type": ChatType.DIALOGS,
                "message_type": "text",
                "content": "Hello?",
            },
        )

        WsAssertions.assert_error(reply, code="DialogNotFoundError")

    async def test_delete_twice(self, ws_user_1, created_dialog_user1_user2):
        """Тест: повторное удаление -> error DialogNotFoundError"""
        data = {"dialog_id": str(created_dialog_user1_user2.id)}
        await ws_user_1.request("dialog_delete", data)

        reply = await ws_user_1.request("dialog_delete", data)

        WsAssertions.assert_error(reply, code="DialogNotFoundError")

    async def test_not_an_interlocutor(
        self,
        ws_user_3,
        ws_user_1,
        ws_user_2,
        created_multiple_messages_in_dialog_1_2,
        created_dialog_user1_user2,
        test_db,
    ):
        """Тест: посторонний -> error UserIsNotDialogInterlocutorError, событий нет, диалог на месте"""
        dialog_id = created_dialog_user1_user2.id

        reply = await ws_user_3.request("dialog_delete", {"dialog_id": str(dialog_id)})

        WsAssertions.assert_error(reply, code="UserIsNotDialogInterlocutorError")
        assert ws_user_1.ws.sent == []
        assert ws_user_2.ws.sent == []
        async for session in test_db.create_session():
            await DatabaseAssertions.assert_exists(session, Dialogs, id=dialog_id)
            await MessageDatabaseAssertions.assert_messages_count(
                session, 3, dialog_id=dialog_id
            )

    async def test_dialog_not_found(self, ws_user_1):
        """Тест: несуществующий диалог -> error DialogNotFoundError"""
        reply = await ws_user_1.request("dialog_delete", {"dialog_id": str(uuid4())})

        WsAssertions.assert_error(reply, code="DialogNotFoundError")

    @pytest.mark.parametrize("data", [{}, {"dialog_id": "123"}, {"chat_id": str(uuid4())}])
    async def test_invalid_data(self, ws_user_1, data):
        """Тест: нет dialog_id или он не UUID -> error ValidationError"""
        reply = await ws_user_1.request("dialog_delete", data)

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_frames_have_uniform_format(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """Тест: все кадры сценария (ack, событие, error) имеют единый формат"""
        data = {"dialog_id": str(created_dialog_user1_user2.id)}

        await ws_user_1.send("dialog_delete", data)
        await ws_user_1.send("dialog_delete", data)  # ошибка

        WsAssertions.assert_all_frames_valid(ws_user_1.ws)
        WsAssertions.assert_all_frames_valid(ws_user_2.ws)
