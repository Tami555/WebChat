"""ws-команды ping / typing / join_chat / leave_chat"""

from uuid import uuid4

from src.schemas.enums import ChatType
from tests.helpers.assertions import WsAssertions


class TestPing:
    async def test_ping(self, ws_user_1):
        reply = await ws_user_1.request("ping")

        data = WsAssertions.assert_ack(reply)
        assert "timestamp" in data


class TestTyping:
    async def test_typing_is_sent_to_other_participant_without_ack(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        frames = await ws_user_1.send(
            "typing",
            {
                "chat_id": str(created_dialog_user1_user2.id),
                "chat_type": "dialog",
                "is_typing": True,
            },
        )
        

        # отправитель ничего не получает
        assert frames == []
        # собеседник получает событие
        data = WsAssertions.assert_event(ws_user_2.ws, "typing")
        assert data["username"] == ws_user_1.user.username
        assert data["chat_id"] == str(created_dialog_user1_user2.id)
        assert data["chat_type"] == "dialog"
        assert data["is_typing"] is True

    async def test_typing_in_group_reaches_all_members_except_sender(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3
    ):
        await ws_user_2.send(
            "typing",
            {
                "chat_id": str(created_group_user1_user2_user3.id),
                "chat_type": "group",
                "is_typing": False,
            },
        )

        assert WsAssertions.assert_event(ws_user_1.ws, "typing")["is_typing"] is False
        WsAssertions.assert_event(ws_user_3.ws, "typing")
        assert ws_user_2.ws.sent == []

    async def test_typing_not_a_member_error(
        self, ws_user_2, ws_user_1, created_dialog_user1_user3
    ):
        frames = await ws_user_2.send(
            "typing",
            {
                "chat_id": str(created_dialog_user1_user3.id),
                "chat_type": "dialog",
            },
        )

        WsAssertions.assert_error(
            frames[0], code="UserIsNotDialogInterlocutorError"
        )
        # событие не ушло третьим лицам
        assert ws_user_1.ws.sent == []

    async def test_typing_chat_not_found(self, ws_user_1):
        frames = await ws_user_1.send(
            "typing", {"chat_id": str(uuid4()), "chat_type": "group"}
        )

        WsAssertions.assert_error(frames[0], code="GroupNotFoundError")

    async def test_typing_invalid_chat_type(self, ws_user_1):
        frames = await ws_user_1.send(
            "typing", {"chat_id": str(uuid4()), "chat_type": "channel"}
        )

        WsAssertions.assert_error(frames[0], code="ValidationError")

    async def test_typing_works_when_other_side_is_offline(
        self, ws_user_1, created_dialog_user1_user2
    ):
        """Собеседник не в сети: ничего не падает"""
        frames = await ws_user_1.send(
            "typing",
            {"chat_id": str(created_dialog_user1_user2.id), "chat_type": "dialog"},
        )

        assert frames == []


class TestJoinLeaveChat:
    async def test_join_chat(self, ws_user_1, ws_manager, created_dialog_user1_user2):
        reply = await ws_user_1.request(
            "join_chat",
            {"chat_id": str(created_dialog_user1_user2.id), "chat_type": "dialog"},
        )

        assert WsAssertions.assert_ack(reply) is None
        assert ws_manager.get_user_chat(ws_user_1.user.username) == (
            created_dialog_user1_user2.id,
            ChatType.DIALOGS,
        )

    async def test_leave_chat(self, ws_user_1, ws_manager, created_dialog_user1_user2):
        await ws_user_1.request(
            "join_chat",
            {"chat_id": str(created_dialog_user1_user2.id), "chat_type": "dialog"},
        )

        reply = await ws_user_1.request("leave_chat")

        assert WsAssertions.assert_ack(reply) is None
        assert ws_manager.get_user_chat(ws_user_1.user.username) is None

    async def test_join_chat_not_a_member(
        self, ws_user_2, ws_manager, created_dialog_user1_user3
    ):
        reply = await ws_user_2.request(
            "join_chat",
            {"chat_id": str(created_dialog_user1_user3.id), "chat_type": "dialog"},
        )

        WsAssertions.assert_error(reply, code="UserIsNotDialogInterlocutorError")
        assert ws_manager.get_user_chat(ws_user_2.user.username) is None

    async def test_join_group_not_a_member(
        self, ws_user_2, ws_manager, created_group_user1_user3
    ):
        reply = await ws_user_2.request(
            "join_chat",
            {"chat_id": str(created_group_user1_user3.id), "chat_type": "group"},
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupMemberError")

    async def test_join_changes_chat(
        self,
        ws_user_1,
        ws_manager,
        created_dialog_user1_user2,
        created_dialog_user1_user3,
    ):
        """Пользователь находится только в одном чате: новый join заменяет прежний"""
        for dialog in (created_dialog_user1_user2, created_dialog_user1_user3):
            await ws_user_1.request(
                "join_chat", {"chat_id": str(dialog.id), "chat_type": "dialog"}
            )

        assert ws_manager.get_user_chat(ws_user_1.user.username)[0] == (
            created_dialog_user1_user3.id
        )
