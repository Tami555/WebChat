from datetime import datetime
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
    MessageIdRequest,
    DialogIdRequest,
    DeleteDialogCommandData,
    DeleteDialogResponse,
    DialogDeletedEventData,
    MessageDeleteCommandData,
    DeleteChatMessagesCommandData,
    DeleteMessageResponse,
    DeleteChatMessagesResponse,
    ShortMessageResponse,
    MessageResponse,
    MessagesPageResponse,
    MessageDeletedEventData,
    ChatMessagesDeletedEventData,
)
from src.schemas.enums import ChatType, GroupMemberRole


class TestCreateGroupWithMembersRequest:
    """Тесты схемы создания группы"""

    def test_valid(self):
        """Тест: корректные данные, значения по умолчанию (без описания и участников)"""
        data = CreateGroupWithMembersRequest(title="Group", is_private=False)

        assert data.title == "Group"
        assert data.description is None
        assert data.members == []

    @pytest.mark.parametrize("title", ["", "   ", "\t\n"])
    def test_blank_title(self, title):
        """Тест: пустое название или из одних пробелов -> ошибка валидации"""
        with pytest.raises(ValidationError):
            CreateGroupWithMembersRequest(title=title, is_private=False)

    def test_title_length_boundaries(self):
        """Тест: название до 100 символов допустимо, 101 символ -> ошибка"""
        CreateGroupWithMembersRequest(title="a" * 100, is_private=False)

        with pytest.raises(ValidationError):
            CreateGroupWithMembersRequest(title="a" * 101, is_private=False)

    def test_is_private_is_required(self):
        """Тест: поле is_private обязательно"""
        with pytest.raises(ValidationError):
            CreateGroupWithMembersRequest(title="Group")


class TestUpdateGroupRequest:
    """Тесты схемы редактирования группы"""

    def test_all_fields_optional(self):
        """Тест: все поля необязательны (пустой запрос допустим)"""
        data = UpdateGroupRequest()

        assert data.model_dump(exclude_none=True) == {}

    def test_only_sent_fields_are_set(self):
        """Тест: в model_fields_set попадают только переданные поля"""
        data = UpdateGroupRequest(title="New")

        assert data.model_fields_set == {"title"}

    @pytest.mark.parametrize("title", ["", "   "])
    def test_blank_title(self, title):
        """Тест: пустое название или из одних пробелов -> ошибка валидации"""
        with pytest.raises(ValidationError):
            UpdateGroupRequest(title=title)

    @pytest.mark.parametrize("field", ["title", "is_private", "avatar_url"])
    def test_not_nullable_fields_cannot_be_null(self, field):
        """Название, приватность и ссылку на аватарку нельзя "очистить" (null)"""
        with pytest.raises(ValidationError):
            UpdateGroupRequest(**{field: None})

    def test_description_can_be_cleared(self):
        """Тест: описание можно очистить, передав null"""
        data = UpdateGroupRequest(title="x", description=None)

        assert "description" in data.model_fields_set
        assert data.description is None

    def test_avatar_delete_false_is_normalized_to_none(self):
        """Тест: avatar_delete=False превращается в None, True сохраняется"""
        assert UpdateGroupRequest(avatar_delete=False).avatar_delete is None
        assert UpdateGroupRequest(avatar_delete=True).avatar_delete is True

    def test_avatar_delete_false_alone_means_empty_update(self):
        """Тест: один avatar_delete=False считается пустым запросом"""
        data = UpdateGroupRequest(avatar_delete=False)

        assert data.model_dump(exclude_none=True) == {}


class TestMessageUpdateRequest:
    """Тесты схемы редактирования сообщения"""

    @pytest.mark.parametrize(
        "flag", ["content_delete", "reply_message_delete", "file_delete"]
    )
    def test_false_flags_are_normalized_to_none(self, flag):
        """Тест: флаги *_delete со значением False превращаются в None"""
        data = MessageUpdateRequest(id=uuid4(), **{flag: False})

        assert getattr(data, flag) is None

    @pytest.mark.parametrize(
        "flag", ["content_delete", "reply_message_delete", "file_delete"]
    )
    def test_true_flags_are_kept(self, flag):
        """Тест: флаги *_delete со значением True сохраняются"""
        data = MessageUpdateRequest(id=uuid4(), **{flag: True})

        assert getattr(data, flag) is True

    def test_only_id_means_empty_update(self):
        """Тест: запрос только с id считается пустым (менять нечего)"""
        data = MessageUpdateRequest(id=uuid4())

        assert data.model_dump(exclude={"id"}, exclude_none=True) == {}


class TestWebSocketCommandData:
    """Данные ws-команд собираются из обычных схем + идентификаторы"""

    def test_update_group_command(self):
        """Тест: команда редактирования группы содержит group_id, а правила обычной схемы (название) продолжают действовать"""
        group_id = uuid4()

        data = UpdateGroupCommandData(group_id=group_id, title="New")

        assert data.group_id == group_id
        assert data.title == "New"
        # правила обычной схемы действуют и в команде
        with pytest.raises(ValidationError):
            UpdateGroupCommandData(group_id=group_id, title="   ")

    def test_group_id_is_required(self):
        """Тест: group_id обязателен в командах групп"""
        with pytest.raises(ValidationError):
            UpdateGroupCommandData(title="New")
        with pytest.raises(ValidationError):
            DeleteGroupCommandData()

    def test_group_id_must_be_uuid(self):
        """Тест: group_id должен быть корректным UUID"""
        with pytest.raises(ValidationError):
            DeleteGroupCommandData(group_id="not-a-uuid")

    def test_add_members_command(self):
        """Тест: команда добавления участников (group_id + список участников)"""
        group_id, user_id = uuid4(), uuid4()

        data = AddGroupMembersCommandData(group_id=group_id, members=[user_id])

        assert data.members == [user_id]

    def test_remove_member_command(self):
        """Тест: команда исключения участника (group_id + user_id)"""
        group_id, user_id = uuid4(), uuid4()

        data = RemoveMemberCommandData(group_id=group_id, user_id=user_id)

        assert (data.group_id, data.user_id) == (group_id, user_id)

    def test_update_member_role_command(self):
        """Тест: команда изменения роли, роль превращается в GroupMemberRole"""
        data = UpdateMemberRoleCommandData(
            group_id=uuid4(), user_id=uuid4(), role="admin"
        )

        assert data.role == GroupMemberRole.ADMIN

    def test_update_member_role_invalid_role(self):
        """Тест: несуществующая роль -> ошибка валидации"""
        with pytest.raises(ValidationError):
            UpdateMemberRoleCommandData(
                group_id=uuid4(), user_id=uuid4(), role="superuser"
            )

    def test_transfer_ownership_command(self):
        """Тест: команда передачи прав создателя (group_id + new_owner_id)"""
        group_id, new_owner_id = uuid4(), uuid4()

        data = TransferOwnershipCommandData(group_id=group_id, new_owner_id=new_owner_id)

        assert data.new_owner_id == new_owner_id

    def test_typing_command_defaults(self):
        """Тест: команда typing, is_typing по умолчанию True, chat_type превращается в ChatType"""
        data = TypingCommandData(chat_id=uuid4(), chat_type=ChatType.GROUP)

        assert data.chat_type == ChatType.GROUP
        assert data.is_typing is True

    def test_join_chat_invalid_chat_type(self):
        """Тест: неизвестный тип чата в команде join_chat -> ошибка валидации"""
        with pytest.raises(ValidationError):
            JoinChatCommandData(chat_id=uuid4(), chat_type="channel")


class TestDeleteSchemas:
    """Тесты схем удаления сообщения и очистки чата"""

    def test_message_id_request(self):
        """Тест: MessageIdRequest принимает UUID и отклоняет остальное"""
        message_id = uuid4()

        assert MessageIdRequest(message_id=message_id).message_id == message_id
        with pytest.raises(ValidationError):
            MessageIdRequest(message_id="123")
        with pytest.raises(ValidationError):
            MessageIdRequest()

    def test_message_delete_command_is_message_id_request(self):
        """Тест: команда message_delete - это MessageIdRequest (одно поле message_id)"""
        message_id = uuid4()

        command = MessageDeleteCommandData(message_id=message_id)

        assert isinstance(command, MessageIdRequest)
        assert command.model_dump() == {"message_id": message_id}

    def test_delete_chat_messages_command(self):
        """Тест: команда очистки чата принимает chat_id и chat_type"""
        chat_id = uuid4()

        command = DeleteChatMessagesCommandData(chat_id=chat_id, chat_type=ChatType.GROUP)

        assert command.chat_id == chat_id
        assert command.chat_type == ChatType.GROUP

    @pytest.mark.parametrize(
        "data",
        [
            {"chat_type": ChatType.GROUP},
            {"chat_id": uuid4()},
            {"chat_id": "123", "chat_type": ChatType.GROUP},
            {"chat_id": uuid4(), "chat_type": "channel"},
        ],
    )
    def test_delete_chat_messages_command_invalid(self, data):
        """Тест: без chat_id/chat_type, с невалидным UUID или типом чата -> ошибка валидации"""
        with pytest.raises(ValidationError):
            DeleteChatMessagesCommandData(**data)

    def test_delete_message_response(self):
        """Тест: ответ на удаление сообщения содержит id, чат, тип чата и время удаления"""
        message_id, chat_id = uuid4(), uuid4()

        response = DeleteMessageResponse(
            message_id=message_id,
            chat_id=chat_id,
            chat_type=ChatType.DIALOGS,
            deleted_at=datetime(2025, 1, 2, 3, 4, 5),
        )

        assert response.chat_type == ChatType.DIALOGS
        assert set(response.model_dump()) == {
            "message_id",
            "chat_id",
            "chat_type",
            "deleted_at",
        }

    def test_delete_chat_messages_response_counter_is_required(self):
        """Тест: ответ на очистку чата обязательно содержит deleted_messages"""
        with pytest.raises(ValidationError):
            DeleteChatMessagesResponse(chat_id=uuid4(), chat_type=ChatType.GROUP)

    def test_event_data_extends_response(self):
        """Тест: данные событий - это ответы + (для очистки чата) username удалившего"""
        message_event = MessageDeletedEventData(
            message_id=uuid4(),
            chat_id=uuid4(),
            chat_type=ChatType.GROUP,
            deleted_at=datetime.now(),
        )
        chat_event = ChatMessagesDeletedEventData(
            chat_id=uuid4(), chat_type=ChatType.GROUP, deleted_messages=3, deleted_by="tami"
        )

        assert isinstance(message_event, DeleteMessageResponse)
        assert isinstance(chat_event, DeleteChatMessagesResponse)
        assert chat_event.deleted_by == "tami"
        with pytest.raises(ValidationError):
            ChatMessagesDeletedEventData(
                chat_id=uuid4(), chat_type=ChatType.GROUP, deleted_messages=3
            )


class TestMessageResponseSchemas:
    """Тесты схем ответов сообщений (id, ответное сообщение, страница с курсором)"""

    @staticmethod
    def message_data(**extra) -> dict:
        return {
            "id": uuid4(),
            "type": "text",
            "created_at": datetime(2025, 1, 2, 3, 4, 5),
            "content": "text",
            "is_edited": False,
            **extra,
        }

    def test_short_message_requires_id(self):
        """Тест: в сокращённой схеме сообщения (она же reply_message) id обязателен"""
        data = self.message_data()
        data.pop("id")

        with pytest.raises(ValidationError):
            ShortMessageResponse(**data)

    def test_reply_message_contains_id(self):
        """Тест: в reply_message есть id исходного сообщения (для прокрутки к нему)"""
        target_id = uuid4()

        message = MessageResponse(
            **self.message_data(reply_message=self.message_data(id=target_id))
        )

        assert message.reply_message.id == target_id
        assert message.model_dump()["reply_message"]["id"] == target_id

    def test_message_without_reply(self):
        """Тест: у обычного сообщения reply_message=None"""
        assert MessageResponse(**self.message_data()).reply_message is None

    def test_page_requires_flags(self):
        """Тест: у страницы сообщений обязательны оба признака продолжения"""
        with pytest.raises(ValidationError):
            MessagesPageResponse(items=[], has_more_before=True)
        with pytest.raises(ValidationError):
            MessagesPageResponse(items=[], has_more_after=True)

    def test_page(self):
        """Тест: страница хранит сообщения и признаки продолжения в обе стороны"""
        page = MessagesPageResponse(
            items=[MessageResponse(**self.message_data())],
            has_more_before=True,
            has_more_after=False,
        )

        assert len(page.items) == 1
        assert page.has_more_before is True
        assert page.has_more_after is False


class TestDialogSchemas:
    """Тесты схем удаления диалога"""

    def test_dialog_id_request(self):
        """Тест: DialogIdRequest принимает UUID и отклоняет остальное"""
        dialog_id = uuid4()

        assert DialogIdRequest(dialog_id=dialog_id).dialog_id == dialog_id
        with pytest.raises(ValidationError):
            DialogIdRequest(dialog_id="123")
        with pytest.raises(ValidationError):
            DialogIdRequest()

    def test_delete_dialog_command_is_dialog_id_request(self):
        """Тест: команда dialog_delete - это DialogIdRequest (одно поле dialog_id)"""
        dialog_id = uuid4()

        command = DeleteDialogCommandData(dialog_id=dialog_id)

        assert isinstance(command, DialogIdRequest)
        assert command.model_dump() == {"dialog_id": dialog_id}

    def test_delete_dialog_response_requires_counter(self):
        """Тест: ответ на удаление диалога обязательно содержит deleted_messages"""
        assert DeleteDialogResponse(dialog_id=uuid4(), deleted_messages=2).deleted_messages == 2
        with pytest.raises(ValidationError):
            DeleteDialogResponse(dialog_id=uuid4())

    def test_dialog_deleted_event_data(self):
        """Тест: данные события содержат dialog_id и username удалившего"""
        dialog_id = uuid4()

        event = DialogDeletedEventData(dialog_id=dialog_id, deleted_by="tami")

        assert event.model_dump() == {"dialog_id": dialog_id, "deleted_by": "tami"}
        with pytest.raises(ValidationError):
            DialogDeletedEventData(dialog_id=dialog_id)
