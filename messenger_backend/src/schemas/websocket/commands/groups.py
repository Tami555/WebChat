from src.schemas import (
    UpdateGroupRequest,
    AddGroupMembersRequest,
    UpdateMemberRoleRequest,
    TransferOwnershipRequest,
    CreateGroupWithMembersRequest,
    GroupIdRequest,
    GroupMemberIdRequest,
)


class CreateGroupCommandData(CreateGroupWithMembersRequest):
    """Команда создания группы"""


class UpdateGroupCommandData(GroupIdRequest, UpdateGroupRequest):
    """Команда изменение группы"""


class DeleteGroupCommandData(GroupIdRequest):
    """Команда удаления группы"""


class AddGroupMembersCommandData(GroupIdRequest, AddGroupMembersRequest):
    """Команда добавления участников в группу"""


class RemoveMemberCommandData(GroupMemberIdRequest):
    """Команда удаления участника из группы"""


class UpdateMemberRoleCommandData(GroupMemberIdRequest, UpdateMemberRoleRequest):
    """Команда изменения роли участника группы"""


class TransferOwnershipCommandData(GroupIdRequest, TransferOwnershipRequest):
    """Команда передачи прав создателя группы"""


class JoinGroupCommandData(GroupIdRequest):
    """Команда входа в группу"""


class LeaveGroupCommandData(GroupIdRequest):
    """Команда выхода из группы"""
