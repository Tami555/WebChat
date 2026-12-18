from pydantic import BaseModel

from src.schemas import (
    ShortGroupResponse,
    ShortUserResponse,
    GroupIdRequest,
    UpdateGroupResponse,
    RemoveGroupMembersResponse,
    UpdateMemberRoleResponse,
    TransferOwnershipResponse,
)


class GroupCreatedEventData(BaseModel):
    """Событие добавления пользователя в только что созданную группу"""

    group: ShortGroupResponse
    created_by: str  # username


class GroupUpdatedEventData(UpdateGroupResponse):
    """Событие изменения информации о группе"""

    updated_by: str  # username


class GroupDeletedEventData(GroupIdRequest, BaseModel):
    """Событие удаления группы"""

    deleted_by: str  # username


class GroupMembersAddedEventData(GroupIdRequest, BaseModel):
    """Событие добавления участников или вступление участника в группу"""

    members: list[ShortUserResponse] | None = None
    added_by: str  # username того, кто добавил
    group: ShortGroupResponse | None = None  # только для новых участников


class GroupMemberRemovedEventData(RemoveGroupMembersResponse):
    """Событие исключения или выхода участника из группы"""

    removed_by: str | None = None  # username


class GroupMemberRoleUpdatedEventData(UpdateMemberRoleResponse):
    """Событие изменения роли участника"""

    updated_by: str  # username


class GroupJoinedEventData(GroupIdRequest):
    """Событие вступления участника в публичную группу"""

    joined_username: str


class GroupLeavedEventData(GroupIdRequest):
    """Событие выхода участника из группы"""

    leaved_username: str


class GroupOwnerChangedEventData(TransferOwnershipResponse):
    """Событие передачи прав создателя группы другому участнику"""
