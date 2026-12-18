"""ws-команды групп: ack отправителю, события остальным, системные сообщения, БД"""

from uuid import uuid4
import pytest

from tests.helpers.assertions import (
    WsAssertions,
    GroupDatabaseAssertions,
)


def system_messages(client) -> list[str]:
    """Тексты системных сообщений, полученных клиентом"""
    return [frame["data"]["content"] for frame in client.ws.frames("system_message_created")]


class TestGroupCreate:
    """Тесты ws-команды group_create"""

    async def test_create_group(
        self, ws_user_1, ws_user_2, ws_user_3, created_user_2, created_user_3, test_db
    ):
        """Тест: группа создаётся, создатель получает ack, добавленные участники - событие group_created"""
        reply = await ws_user_1.request(
            "group_create",
            {
                "title": "New group",
                "description": "About",
                "is_private": False,
                "members": [str(created_user_2.id), str(created_user_3.id)],
            },
        )

        data = WsAssertions.assert_ack(reply)
        assert data["title"] == "New group"
        assert data["is_private"] is False
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_group_exists(
                session, uuid_from(data["id"]), "New group", ws_user_1.user.id
            )

        # добавленные участники получают group_created, создатель - нет
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_created")
            assert event["group"]["id"] == data["id"]
            assert event["created_by"] == ws_user_1.user.username
        WsAssertions.assert_no_event(ws_user_1.ws, "group_created")

    async def test_create_group_with_offline_members(self, ws_user_1, created_user_2):
        """Участники не в сети: группа создается, ошибок нет"""
        reply = await ws_user_1.request(
            "group_create",
            {"title": "G", "is_private": True, "members": [str(created_user_2.id)]},
        )

        WsAssertions.assert_ack(reply)

    @pytest.mark.parametrize("title", ["", "   ", "a" * 101])
    async def test_invalid_title(self, ws_user_1, title):
        """Тест: пустое или слишком длинное название -> error ValidationError"""
        reply = await ws_user_1.request(
            "group_create", {"title": title, "is_private": False}
        )

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_is_private_required(self, ws_user_1):
        """Тест: без is_private -> error ValidationError"""
        reply = await ws_user_1.request("group_create", {"title": "G"})

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_creator_in_members(self, ws_user_1):
        """Тест: создатель в списке участников -> error CreatorIsNotMemberError"""
        reply = await ws_user_1.request(
            "group_create",
            {
                "title": "G",
                "is_private": False,
                "members": [str(ws_user_1.user.id)],
            },
        )

        WsAssertions.assert_error(reply, code="CreatorIsNotMemberError")

    async def test_unknown_member(self, ws_user_1):
        """Тест: несуществующий участник -> error UserNotFoundError"""
        reply = await ws_user_1.request(
            "group_create",
            {"title": "G", "is_private": False, "members": [str(uuid4())]},
        )

        WsAssertions.assert_error(reply, code="UserNotFoundError")


class TestGroupUpdate:
    """Тесты ws-команды group_update"""

    async def test_update_title(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3, test_db
    ):
        """Тест: смена названия, админ получает ack, остальные участники - событие group_updated"""
        group_id = created_group_user1_user2_user3.id

        reply = await ws_user_1.request(
            "group_update", {"group_id": str(group_id), "title": "Renamed"}
        )

        data = WsAssertions.assert_ack(reply)
        assert data == {"group_id": str(group_id), "changes": {"title": "Renamed"}}
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_group_updated(
                session, group_id, expected_title="Renamed"
            )
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_updated")
            assert event["group_id"] == str(group_id)
            assert event["changes"] == {"title": "Renamed"}
            assert event["updated_by"] == ws_user_1.user.username
        WsAssertions.assert_no_event(ws_user_1.ws, "group_updated")

    async def test_update_avatar_url(
        self, ws_user_1, ws_user_2, created_group_user1_user2_user3
    ):
        """Тест: привязка аватарки по ссылке, участники получают изменение"""
        group_id = created_group_user1_user2_user3.id
        avatar_url = f"avatars/groups/{group_id}_ava.png"

        reply = await ws_user_1.request(
            "group_update", {"group_id": str(group_id), "avatar_url": avatar_url}
        )

        assert WsAssertions.assert_ack(reply)["changes"] == {"avatar_url": avatar_url}
        event = WsAssertions.assert_event(ws_user_2.ws, "group_updated")
        assert event["changes"] == {"avatar_url": avatar_url}

    async def test_delete_avatar(
        self, ws_user_1, ws_user_2, created_group_with_avatar
    ):
        """Тест: удаление аватарки, участники получают изменение"""
        reply = await ws_user_1.request(
            "group_update",
            {"group_id": str(created_group_with_avatar.id), "avatar_delete": True},
        )

        assert WsAssertions.assert_ack(reply)["changes"] == {"avatar_url": None}
        WsAssertions.assert_event(ws_user_2.ws, "group_updated")

    async def test_foreign_avatar_url(
        self, ws_user_1, created_group_user1_user2_user3, created_group_user1_user3
    ):
        """Тест: аватарка другой группы -> error InvalidGroupAvatarUrlError"""
        foreign = f"avatars/groups/{created_group_user1_user3.id}_ava.png"

        reply = await ws_user_1.request(
            "group_update",
            {
                "group_id": str(created_group_user1_user2_user3.id),
                "avatar_url": foreign,
            },
        )

        WsAssertions.assert_error(reply, code="InvalidGroupAvatarUrlError")

    async def test_not_admin(
        self, ws_user_2, ws_user_1, created_group_user1_user2_user3
    ):
        """Тест: не админ -> error UserIsNotGroupAdminError, остальным ничего не рассылается"""
        reply = await ws_user_2.request(
            "group_update",
            {"group_id": str(created_group_user1_user2_user3.id), "title": "Hack"},
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupAdminError")
        # остальным ничего не рассылается
        assert ws_user_1.ws.sent == []

    async def test_nothing_to_update(self, ws_user_1, created_group_user1_user2_user3):
        """Тест: нечего менять -> error EmptyGroupUpdateError"""
        reply = await ws_user_1.request(
            "group_update", {"group_id": str(created_group_user1_user2_user3.id)}
        )

        WsAssertions.assert_error(reply, code="EmptyGroupUpdateError")

    async def test_group_not_found(self, ws_user_1):
        """Тест: несуществующая группа -> error GroupNotFoundError"""
        reply = await ws_user_1.request(
            "group_update", {"group_id": str(uuid4()), "title": "x"}
        )

        WsAssertions.assert_error(reply, code="GroupNotFoundError")

    async def test_group_id_required(self, ws_user_1):
        """Тест: без group_id -> error ValidationError"""
        reply = await ws_user_1.request("group_update", {"title": "x"})

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_title_null(self, ws_user_1, created_group_user1_user2_user3):
        """Тест: название null -> error ValidationError"""
        reply = await ws_user_1.request(
            "group_update",
            {"group_id": str(created_group_user1_user2_user3.id), "title": None},
        )

        WsAssertions.assert_error(reply, code="ValidationError")


class TestGroupDelete:
    """Тесты ws-команды group_delete"""

    async def test_delete(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3, test_db
    ):
        """Тест: группа удаляется, все бывшие участники получают событие group_deleted"""
        group_id = created_group_user1_user2_user3.id

        reply = await ws_user_1.request("group_delete", {"group_id": str(group_id)})

        data = WsAssertions.assert_ack(reply)
        assert data["group_id"] == str(group_id)
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_group_not_exists(session, group_id)
        # все бывшие участники узнают об удалении
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_deleted")
            assert event["group_id"] == str(group_id)
            assert event["deleted_by"] == ws_user_1.user.username

    async def test_delete_group_with_messages(
        self, ws_user_1, group_with_avatar_and_messages
    ):
        """Тест: вместе с группой удаляются её сообщения, ack содержит их количество"""
        reply = await ws_user_1.request(
            "group_delete", {"group_id": str(group_with_avatar_and_messages.id)}
        )

        assert WsAssertions.assert_ack(reply)["deleted_messages"] == 3

    async def test_only_creator_can_delete(
        self, ws_user_2, ws_user_1, created_group_user1_user2_user3
    ):
        """Тест: не создатель -> error UserIsNotGroupCreatorError, событий нет"""
        reply = await ws_user_2.request(
            "group_delete", {"group_id": str(created_group_user1_user2_user3.id)}
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupCreatorError")
        assert ws_user_1.ws.sent == []

    async def test_group_not_found(self, ws_user_1):
        """Тест: несуществующая группа -> error GroupNotFoundError"""
        reply = await ws_user_1.request("group_delete", {"group_id": str(uuid4())})

        WsAssertions.assert_error(reply, code="GroupNotFoundError")


class TestGroupMembersAdd:
    """Тесты ws-команды group_members_add"""

    async def test_add_member(
        self,
        ws_user_1,
        ws_user_2,
        ws_user_3,
        created_user_2,
        created_group_user1_user3,
        test_db,
    ):
        """Тест: старые участники получают список новых, новый участник - саму группу, инициатор - только ack"""
        group_id = created_group_user1_user3.id

        reply = await ws_user_1.request(
            "group_members_add",
            {"group_id": str(group_id), "members": [str(created_user_2.id)]},
        )

        data = WsAssertions.assert_ack(reply)
        assert [m["username"] for m in data["members"]] == [created_user_2.username]
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_member_in_group(
                session, group_id, created_user_2.id
            )

        # старые участники узнают, кого добавили (без данных группы)
        old = WsAssertions.assert_event(ws_user_3.ws, "group_members_added")
        assert [m["username"] for m in old["members"]] == [created_user_2.username]
        assert old["added_by"] == ws_user_1.user.username
        assert old["group"] is None
        # новый участник получает саму группу
        new = WsAssertions.assert_event(ws_user_2.ws, "group_members_added")
        assert new["group"]["id"] == str(group_id)
        assert new["members"] is None
        # инициатор получает только ack
        WsAssertions.assert_no_event(ws_user_1.ws, "group_members_added")

    async def test_system_message_for_everyone(
        self, ws_user_1, ws_user_2, ws_user_3, created_user_2, created_group_user1_user3, test_db
    ):
        """Тест: системное сообщение о добавлении получают все (и сохраняется в БД)"""
        await ws_user_1.request(
            "group_members_add",
            {
                "group_id": str(created_group_user1_user3.id),
                "members": [str(created_user_2.id)],
            },
        )

        expected = [f"{created_user_2.username} добавлен(а) в группу"]
        for client in (ws_user_1, ws_user_2, ws_user_3):
            assert system_messages(client) == expected
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_group_last_message_is_system(
                session, created_group_user1_user3.id, expected[0]
            )

    async def test_already_member(
        self, ws_user_1, created_user_3, created_group_user1_user3
    ):
        """Тест: пользователь уже в группе -> error MemberAlreadyExistsError"""
        reply = await ws_user_1.request(
            "group_members_add",
            {
                "group_id": str(created_group_user1_user3.id),
                "members": [str(created_user_3.id)],
            },
        )

        WsAssertions.assert_error(reply, code="MemberAlreadyExistsError")

    async def test_unknown_user(self, ws_user_1, created_group_user1_user3):
        """Тест: несуществующий пользователь -> error UserNotFoundError"""
        reply = await ws_user_1.request(
            "group_members_add",
            {"group_id": str(created_group_user1_user3.id), "members": [str(uuid4())]},
        )

        WsAssertions.assert_error(reply, code="UserNotFoundError")

    async def test_empty_member_list_is_rejected_or_noop(
        self, ws_user_1, created_group_user1_user3
    ):
        """Пустой список: либо ошибка, либо пустой результат, но не падение сервера"""
        reply = await ws_user_1.request(
            "group_members_add",
            {"group_id": str(created_group_user1_user3.id), "members": []},
        )

        assert reply["type"] in ("ack", "error")
        if reply["type"] == "error":
            assert reply["data"]["code"] != "InternalError"

    async def test_not_admin(
        self, ws_user_3, created_user_2, created_group_user1_user3
    ):
        """Тест: не админ -> error UserIsNotGroupAdminError"""
        reply = await ws_user_3.request(
            "group_members_add",
            {
                "group_id": str(created_group_user1_user3.id),
                "members": [str(created_user_2.id)],
            },
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupAdminError")


class TestGroupMemberRemove:
    """Тесты ws-команды group_member_remove"""

    async def test_remove_member(
        self,
        ws_user_1,
        ws_user_2,
        ws_user_3,
        created_group_user1_user2_user3,
        test_db,
    ):
        """Тест: событие получают все, включая исключённого, а системное сообщение - только оставшиеся"""
        group_id = created_group_user1_user2_user3.id

        reply = await ws_user_1.request(
            "group_member_remove",
            {"group_id": str(group_id), "user_id": str(ws_user_3.user.id)},
        )

        data = WsAssertions.assert_ack(reply)
        assert data["user"]["username"] == ws_user_3.user.username
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_member_not_in_group(
                session, group_id, ws_user_3.user.id
            )

        # событие получают все участники, включая исключенного
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_member_removed")
            assert event["user"]["username"] == ws_user_3.user.username
            assert event["removed_by"] == ws_user_1.user.username
        # системное сообщение - только оставшимся (исключенный его не видит)
        text = f"{ws_user_3.user.username} исключен(а) из группы"
        assert system_messages(ws_user_1) == [text]
        assert system_messages(ws_user_2) == [text]
        assert system_messages(ws_user_3) == []

    async def test_cannot_remove_creator(
        self, ws_user_2, created_user_1, group_with_roles
    ):
        """Тест: нельзя исключить создателя -> error CannotModifyGroupCreatorError"""
        reply = await ws_user_2.request(
            "group_member_remove",
            {"group_id": str(group_with_roles.id), "user_id": str(created_user_1.id)},
        )

        WsAssertions.assert_error(reply, code="CannotModifyGroupCreatorError")

    async def test_not_admin(self, ws_user_3, created_user_2, group_with_roles):
        """Тест: не админ -> error UserIsNotGroupAdminError"""
        reply = await ws_user_3.request(
            "group_member_remove",
            {"group_id": str(group_with_roles.id), "user_id": str(created_user_2.id)},
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupAdminError")

    async def test_member_not_found(self, ws_user_1, created_group_user1_user2_user3):
        """Тест: исключаемого нет в группе -> обычная ошибка (не InternalError)"""
        reply = await ws_user_1.request(
            "group_member_remove",
            {
                "group_id": str(created_group_user1_user2_user3.id),
                "user_id": str(uuid4()),
            },
        )

        assert reply["type"] == "error"
        assert reply["data"]["code"] != "InternalError"


class TestGroupMemberRoleUpdate:
    """Тесты ws-команды group_member_role_update"""

    async def test_make_admin(
        self, ws_user_1, ws_user_2, ws_user_3, group_with_roles, test_db
    ):
        """Тест: участник становится админом, остальные получают событие group_member_role_updated"""
        from src.schemas.enums import GroupMemberRole

        reply = await ws_user_1.request(
            "group_member_role_update",
            {
                "group_id": str(group_with_roles.id),
                "user_id": str(ws_user_3.user.id),
                "role": "admin",
            },
        )

        data = WsAssertions.assert_ack(reply)
        assert data["user"] == {"username": ws_user_3.user.username, "role": "admin"}
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_member_role(
                session, group_with_roles.id, ws_user_3.user.id, GroupMemberRole.ADMIN
            )
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_member_role_updated")
            assert event["user"]["role"] == "admin"
            assert event["updated_by"] == ws_user_1.user.username
        WsAssertions.assert_no_event(ws_user_1.ws, "group_member_role_updated")

    async def test_invalid_role(self, ws_user_1, group_with_roles, created_user_3):
        """Тест: несуществующая роль -> error ValidationError"""
        reply = await ws_user_1.request(
            "group_member_role_update",
            {
                "group_id": str(group_with_roles.id),
                "user_id": str(created_user_3.id),
                "role": "superuser",
            },
        )

        WsAssertions.assert_error(reply, code="ValidationError")

    async def test_not_admin(self, ws_user_3, created_user_2, group_with_roles):
        """Тест: не админ -> error UserIsNotGroupAdminError"""
        reply = await ws_user_3.request(
            "group_member_role_update",
            {
                "group_id": str(group_with_roles.id),
                "user_id": str(created_user_2.id),
                "role": "member",
            },
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupAdminError")


class TestGroupJoinLeave:
    """Тесты ws-команд group_join и group_leave"""

    async def test_join_public_group(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user3, test_db
    ):
        """Тест: вступление в публичную группу, участники получают group_joined, системное сообщение видят все"""
        group_id = created_group_user1_user3.id

        reply = await ws_user_2.request("group_join", {"group_id": str(group_id)})

        data = WsAssertions.assert_ack(reply)
        assert data["group_id"] == str(group_id)
        assert "joined_at" in data
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_member_in_group(
                session, group_id, ws_user_2.user.id
            )
        for client in (ws_user_1, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_joined")
            assert event["joined_username"] == ws_user_2.user.username
        WsAssertions.assert_no_event(ws_user_2.ws, "group_joined")
        # системное сообщение видят все, включая вступившего
        text = f"{ws_user_2.user.username} присоединился(ась) к группе"
        for client in (ws_user_1, ws_user_2, ws_user_3):
            assert system_messages(client) == [text]

    async def test_join_private_group(
        self, ws_user_2, created_private_group_user1_user3
    ):
        """Тест: вступление в приватную группу -> error GroupIsPrivateError"""
        reply = await ws_user_2.request(
            "group_join", {"group_id": str(created_private_group_user1_user3.id)}
        )

        WsAssertions.assert_error(reply, code="GroupIsPrivateError")

    async def test_join_when_already_member(
        self, ws_user_3, created_group_user1_user3
    ):
        """Тест: пользователь уже в группе -> error MemberAlreadyExistsError"""
        reply = await ws_user_3.request(
            "group_join", {"group_id": str(created_group_user1_user3.id)}
        )

        WsAssertions.assert_error(reply, code="MemberAlreadyExistsError")

    async def test_leave_group(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3, test_db
    ):
        """Тест: выход из группы, остальные получают group_leaved, системное сообщение видят только оставшиеся"""
        group_id = created_group_user1_user2_user3.id

        reply = await ws_user_3.request("group_leave", {"group_id": str(group_id)})

        data = WsAssertions.assert_ack(reply)
        assert data["group_id"] == str(group_id)
        assert "leaved_at" in data
        async for session in test_db.create_session():
            await GroupDatabaseAssertions.assert_member_not_in_group(
                session, group_id, ws_user_3.user.id
            )
        for client in (ws_user_1, ws_user_2):
            event = WsAssertions.assert_event(client.ws, "group_leaved")
            assert event["leaved_username"] == ws_user_3.user.username
        WsAssertions.assert_no_event(ws_user_3.ws, "group_leaved")
        text = f"{ws_user_3.user.username} покинул(а) группу"
        assert system_messages(ws_user_1) == [text]
        assert system_messages(ws_user_2) == [text]
        assert system_messages(ws_user_3) == []

    async def test_creator_cannot_leave(
        self, ws_user_1, created_group_user1_user2_user3
    ):
        """Тест: создатель не может выйти -> error CannotModifyGroupCreatorError"""
        reply = await ws_user_1.request(
            "group_leave", {"group_id": str(created_group_user1_user2_user3.id)}
        )

        WsAssertions.assert_error(reply, code="CannotModifyGroupCreatorError")

    async def test_leave_not_a_member(self, ws_user_2, created_group_user1_user3):
        """Тест: выход не участника -> обычная ошибка (не InternalError)"""
        reply = await ws_user_2.request(
            "group_leave", {"group_id": str(created_group_user1_user3.id)}
        )

        assert reply["type"] == "error"
        assert reply["data"]["code"] != "InternalError"


class TestGroupTransferOwner:
    """Тесты ws-команды group_transfer_owner"""

    async def test_transfer(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3, test_db
    ):
        """Тест: права переданы, участники получают group_owner_changed и системное сообщение"""
        group_id = created_group_user1_user2_user3.id

        reply = await ws_user_1.request(
            "group_transfer_owner",
            {"group_id": str(group_id), "new_owner_id": str(ws_user_3.user.id)},
        )

        data = WsAssertions.assert_ack(reply)
        assert data == {
            "group_id": str(group_id),
            "old_owner_username": ws_user_1.user.username,
            "new_owner_username": ws_user_3.user.username,
        }
        for client in (ws_user_2, ws_user_3):
            event = WsAssertions.assert_event(client.ws, "group_owner_changed")
            assert event["new_owner_username"] == ws_user_3.user.username
        WsAssertions.assert_no_event(ws_user_1.ws, "group_owner_changed")
        text = (
            f"{ws_user_1.user.username} передал(а) права создателя группы "
            f"пользователю {ws_user_3.user.username}"
        )
        for client in (ws_user_1, ws_user_2, ws_user_3):
            assert system_messages(client) == [text]

    async def test_only_creator(
        self, ws_user_2, created_user_3, created_group_user1_user2_user3
    ):
        """Тест: не создатель -> error UserIsNotGroupCreatorError"""
        reply = await ws_user_2.request(
            "group_transfer_owner",
            {
                "group_id": str(created_group_user1_user2_user3.id),
                "new_owner_id": str(created_user_3.id),
            },
        )

        WsAssertions.assert_error(reply, code="UserIsNotGroupCreatorError")

    async def test_transfer_to_self(
        self, ws_user_1, created_group_user1_user2_user3
    ):
        """Тест: передача самому себе -> error AlreadyGroupCreatorError"""
        reply = await ws_user_1.request(
            "group_transfer_owner",
            {
                "group_id": str(created_group_user1_user2_user3.id),
                "new_owner_id": str(ws_user_1.user.id),
            },
        )

        WsAssertions.assert_error(reply, code="AlreadyGroupCreatorError")

    async def test_new_owner_not_a_member(
        self, ws_user_1, created_user_2, created_group_user1_user3
    ):
        """Тест: новый создатель не участник группы -> обычная ошибка (не InternalError)"""
        reply = await ws_user_1.request(
            "group_transfer_owner",
            {
                "group_id": str(created_group_user1_user3.id),
                "new_owner_id": str(created_user_2.id),
            },
        )

        assert reply["type"] == "error"
        assert reply["data"]["code"] != "InternalError"


class TestAllFramesAreUniform:
    """Тесты единого формата всех кадров сервера"""

    async def test_every_frame_received_in_a_scenario_has_uniform_format(
        self, ws_user_1, ws_user_2, ws_user_3, created_group_user1_user2_user3
    ):
        """Тест: в сценарии с успешными командами и ошибкой все полученные кадры имеют формат type, request_id, data"""
        group_id = str(created_group_user1_user2_user3.id)
        await ws_user_1.send("group_update", {"group_id": group_id, "title": "A"})
        await ws_user_1.send("group_member_remove", {"group_id": group_id, "user_id": str(ws_user_3.user.id)})
        await ws_user_1.send("group_delete", {"group_id": group_id})
        await ws_user_1.send("group_delete", {"group_id": group_id})  # ошибка

        for client in (ws_user_1, ws_user_2, ws_user_3):
            WsAssertions.assert_all_frames_valid(client.ws)


def uuid_from(value: str):
    from uuid import UUID

    return UUID(value)
