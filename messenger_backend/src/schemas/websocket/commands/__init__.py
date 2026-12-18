__all__ = (
    # группы
    "CreateGroupCommandData",
    "UpdateGroupCommandData",
    "DeleteGroupCommandData",
    "AddGroupMembersCommandData",
    "RemoveMemberCommandData",
    "UpdateMemberRoleCommandData",
    "TransferOwnershipCommandData",
    "JoinGroupCommandData",
    "LeaveGroupCommandData",
    # чаты
    "JoinChatCommandData",
    "TypingCommandData",
    "DeleteChatMessagesCommandData",
    # сообщения
    "MessageCreateCommandData",
    "MessageUpdateCommandData",
    "MessageDeleteCommandData",
)


from .groups import (
    CreateGroupCommandData,
    UpdateGroupCommandData,
    DeleteGroupCommandData,
    AddGroupMembersCommandData,
    RemoveMemberCommandData,
    UpdateMemberRoleCommandData,
    TransferOwnershipCommandData,
    JoinGroupCommandData,
    LeaveGroupCommandData,
)

from .chats import JoinChatCommandData, TypingCommandData, DeleteChatMessagesCommandData
from .messages import (
    MessageCreateCommandData,
    MessageUpdateCommandData,
    MessageDeleteCommandData,
)
