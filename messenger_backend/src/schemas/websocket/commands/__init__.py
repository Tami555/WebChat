__all__ = (
    # диалоги
    "DeleteDialogCommandData",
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


from .dialogs import DeleteDialogCommandData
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
