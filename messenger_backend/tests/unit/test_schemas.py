from uuid import uuid4
import pytest
from pydantic import ValidationError

from src.schemas import (
    CreateGroupWithMembersRequest,
    UpdateGroupRequest,
    MessageUpdateRequest,
    UpdateGroupCommandData,
    AddGroupMembersCommandData,
    RemoveMemberCommandData,
    UpdateMemberRoleCommandData,
    TransferOwnershipCommandData,
    DeleteGroupCommandData,
    TypingCommandData,
    JoinChatCommandData,
)
from src.schemas.enums import ChatType, GroupMemberRole


class TestCreateGroupWithMembersRequest:
    def test_valid(self):
        data = CreateGroupWithMembersRequest(title="Group", is_private=False)

        assert data.title == "Group"
        assert data.description is None
        assert data.members == []

    @pytest.mark.parametrize("title", ["", "   ", "\t\n"])
    def test_blank_title(self, title):
        with pytest.raises(ValidationError):
            CreateGroupWithMembersRequest(title=title, is_private=False)

    def test_title_length_boundaries(self):
        CreateGroupWithMembersRequest(title="a" * 100, is_private=False)

        with pytest.raises(ValidationError):
            CreateGroupWithMembersRequest(title="a" * 101, is_private=False)

    def test_is_private_is_required(self):
        with pytest.raises(ValidationError):
            CreateGroupWithMembersRequest(title="Group")


class TestUpdateGroupRequest:
    def test_all_fields_optional(self):
        data = UpdateGroupRequest()

        assert data.model_dump(exclude_none=True) == {}

    def test_only_sent_fields_are_set(self):
        data = UpdateGroupRequest(title="New")

        assert data.model_fields_set == {"title"}

    @pytest.mark.parametrize("title", ["", "   "])
    def test_blank_title(self, title):
        with pytest.raises(ValidationError):
            UpdateGroupRequest(title=title)

    @pytest.mark.parametrize("field", ["title", "is_private", "avatar_url"])
    def test_not_nullable_fields_cannot_be_null(self, field):
        """Название, приватность и ссылку на аватарку нельзя "очистить" (null)"""
        with pytest.raises(ValidationError):
            UpdateGroupRequest(**{field: None})

    def test_description_can_be_cleared(self):
        data = UpdateGroupRequest(title="x", description=None)

        assert "description" in data.model_fields_set
        assert data.description is None

    def test_avatar_delete_false_is_normalized_to_none(self):
        assert UpdateGroupRequest(avatar_delete=False).avatar_delete is None
        assert UpdateGroupRequest(avatar_delete=True).avatar_delete is True

    def test_avatar_delete_false_alone_means_empty_update(self):
        data = UpdateGroupRequest(avatar_delete=False)

        assert data.model_dump(exclude_none=True) == {}


class TestMessageUpdateRequest:
    @pytest.mark.parametrize(
        "flag", ["content_delete", "reply_message_delete", "file_delete"]
    )
    def test_false_flags_are_normalized_to_none(self, flag):
        data = MessageUpdateRequest(id=uuid4(), **{flag: False})

        assert getattr(data, flag) is None

    @pytest.mark.parametrize(
        "flag", ["content_delete", "reply_message_delete", "file_delete"]
    )
    def test_true_flags_are_kept(self, flag):
        data = MessageUpdateRequest(id=uuid4(), **{flag: True})

        assert getattr(data, flag) is True

    def test_only_id_means_empty_update(self):
        data = MessageUpdateRequest(id=uuid4())

        assert data.model_dump(exclude={"id"}, exclude_none=True) == {}


class TestWebSocketCommandData:
    """Данные ws-команд собираются из обычных схем + идентификаторы"""

    def test_update_group_command(self):
        group_id = uuid4()

        data = UpdateGroupCommandData(group_id=group_id, title="New")

        assert data.group_id == group_id
        assert data.title == "New"
        # правила обычной схемы действуют и в команде
        with pytest.raises(ValidationError):
            UpdateGroupCommandData(group_id=group_id, title="   ")

    def test_group_id_is_required(self):
        with pytest.raises(ValidationError):
            UpdateGroupCommandData(title="New")
        with pytest.raises(ValidationError):
            DeleteGroupCommandData()

    def test_group_id_must_be_uuid(self):
        with pytest.raises(ValidationError):
            DeleteGroupCommandData(group_id="not-a-uuid")

    def test_add_members_command(self):
        group_id, user_id = uuid4(), uuid4()

        data = AddGroupMembersCommandData(group_id=group_id, members=[user_id])

        assert data.members == [user_id]

    def test_remove_member_command(self):
        group_id, user_id = uuid4(), uuid4()

        data = RemoveMemberCommandData(group_id=group_id, user_id=user_id)

        assert (data.group_id, data.user_id) == (group_id, user_id)

    def test_update_member_role_command(self):
        data = UpdateMemberRoleCommandData(
            group_id=uuid4(), user_id=uuid4(), role="admin"
        )

        assert data.role == GroupMemberRole.ADMIN

    def test_update_member_role_invalid_role(self):
        with pytest.raises(ValidationError):
            UpdateMemberRoleCommandData(
                group_id=uuid4(), user_id=uuid4(), role="superuser"
            )

    def test_transfer_ownership_command(self):
        group_id, new_owner_id = uuid4(), uuid4()

        data = TransferOwnershipCommandData(group_id=group_id, new_owner_id=new_owner_id)

        assert data.new_owner_id == new_owner_id

    def test_typing_command_defaults(self):
        data = TypingCommandData(chat_id=uuid4(), chat_type="group")

        assert data.chat_type == ChatType.GROUP
        assert data.is_typing is True

    def test_join_chat_invalid_chat_type(self):
        with pytest.raises(ValidationError):
            JoinChatCommandData(chat_id=uuid4(), chat_type="channel")
