"""ws-команды ping / typing / join_chat / leave_chat"""

from uuid import uuid4

from src.schemas.enums import ChatType
from tests.helpers.assertions import WsAssertions


class TestPing:
    """Тесты ws-команды ping"""

    async def test_ping(self, ws_user_1):
        """Тест: ping -> ack с временной меткой"""
        reply = await ws_user_1.request("ping")

        data = WsAssertions.assert_ack(reply)
        assert "timestamp" in data


class TestTyping:
    """Тесты ws-команды typing (статус печатания)"""

    async def test_typing_is_sent_to_other_participant_without_ack(
        self, ws_user_1, ws_user_2, created_dialog_user1_user2
    ):
        """Тест: собеседник получает событие typing, отправитель ack не получает"""
        frames = await ws_user_1.send(
            "typing",
            {
                "chat_id": str(created_dialog_user1_user2.id),
                "chat_type": ChatType.DIALOGS,
                "is_typing": True,
            },
        )
        

        # отправитель ничего не получает
        assert frames == []
        # собеседник получает событие
        data = WsAssertions.assert_event(ws_user_2.ws, "typing")
        assert data["username"] == ws_user_1.user.username
        assert data["chat_id"] == str(created_dialog_user1_user2.id)
        assert data["chat_type"] == ChatType.DIALOGS
        assert data["is_typing"] is True

    async def test_typing_in_group_reaches_all_members_except_sender(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3
    ):
        """Тест: в группе событие typing получают все участники, кроме отправителя"""
        await ws_user_2.send(
            "typing",
            {
                "chat_id": str(created_group_user1_user2_user3.id),
                "chat_type": ChatType.GROUP,
                "is_typing": False,
            },
        )

        assert WsAssertions.assert_event(ws_user_1.ws, "typing")["is_typing"] is False
        WsAssertions.assert_event(ws_user_3.ws, "typing")
        assert ws_user_2.ws.sent == []

    async def test_typing_not_a_member_error(
        self, ws_user_2, ws_user_1, created_dialog_user1_user3
    ):
        """Тест: не участник диалога -> error, событие никому не уходит"""
        frames = await ws_user_2.send(
            "typing",
            {
                "chat_id": str(created_dialog_user1_user3.id),
                "chat_type": ChatType.DIALOGS,
            },
        )

        WsAssertions.assert_error(
            frames[0], code="UserIsNotDialogInterlocutorError"
        )
        # событие не ушло третьим лицам
        assert ws_user_1.ws.sent == []

    async def test_typing_chat_not_found(self, ws_user_1):
        """Тест: несуществующая группа -> error GroupNotFoundError"""
        frames = await ws_user_1.send(
            "typing", {"chat_id": str(uuid4()), "chat_type": ChatType.GROUP}
        )

        WsAssertions.assert_error(frames[0], code="GroupNotFoundError")

    async def test_typing_invalid_chat_type(self, ws_user_1):
        """Тест: неизвестный тип чата -> error ValidationError"""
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
            {"chat_id": str(created_dialog_user1_user2.id), "chat_type": ChatType.DIALOGS},
        )

        assert frames == []


class TestJoinLeaveChat:
    """Тесты ws-команд join_chat и leave_chat (присутствие в чате)"""

    async def test_join_chat(self, ws_user_1, ws_manager, created_dialog_user1_user2):
        """Тест: после join_chat пользователь числится в этом чате"""
        reply = await ws_user_1.request(
            "join_chat",
            {"chat_id": str(created_dialog_user1_user2.id), "chat_type": ChatType.DIALOGS},
        )

        assert WsAssertions.assert_ack(reply) is None
        assert ws_manager.get_user_chat(ws_user_1.user.username) == (
            created_dialog_user1_user2.id,
            ChatType.DIALOGS,
        )

    async def test_leave_chat(self, ws_user_1, ws_manager, created_dialog_user1_user2):
        """Тест: после leave_chat пользователь не числится ни в одном чате"""
        await ws_user_1.request(
            "join_chat",
            {"chat_id": str(created_dialog_user1_user2.id), "chat_type": ChatType.DIALOGS},
        )

        reply = await ws_user_1.request("leave_chat")

        assert WsAssertions.assert_ack(reply) is None
        assert ws_manager.get_user_chat(ws_user_1.user.username) is None

    async def test_join_chat_not_a_member(
        self, ws_user_2, ws_manager, created_dialog_user1_user3
    ):
        """Тест: вход в чужой диалог -> error, в чат пользователь не попадает"""
        reply = await ws_user_2.request(
            "join_chat",
            {"chat_id": str(created_dialog_user1_user3.id), "chat_type": ChatType.DIALOGS},
        )

        WsAssertions.assert_error(reply, code="UserIsNotDialogInterlocutorError")
        assert ws_manager.get_user_chat(ws_user_2.user.username) is None

    async def test_join_group_not_a_member(
        self, ws_user_2, ws_manager, created_group_user1_user3
    ):
        """Тест: вход в группу, где пользователь не участник -> error UserIsNotGroupMemberError"""
        reply = await ws_user_2.request(
            "join_chat",
            {"chat_id": str(created_group_user1_user3.id), "chat_type": ChatType.GROUP},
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
                "join_chat", {"chat_id": str(dialog.id), "chat_type": ChatType.DIALOGS}
            )

        assert ws_manager.get_user_chat(ws_user_1.user.username)[0] == (
            created_dialog_user1_user3.id
        )
