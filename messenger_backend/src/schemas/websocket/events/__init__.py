__all__ = (
    # общие
    "ErrorEventData",
    "PongEventData",
    # чаты
    "TypingEventData",
    "ChatMessagesDeletedEventData",
    # диалоги
    "DialogDeletedEventData",
    # группы
    "GroupCreatedEventData",
    "GroupUpdatedEventData",
    "GroupDeletedEventData",
    "GroupMembersAddedEventData",
    "GroupMemberRemovedEventData",
    "GroupMemberRoleUpdatedEventData",
    "GroupOwnerChangedEventData",
    "GroupJoinedEventData",
    "GroupLeavedEventData",
    # сообщения
    "SystemMessageCreatedEventData",
    "MessageCreatedEventData",
    "MessageUpdatedEventData",
    "MessageDeletedEventData",
)


from .common import ErrorEventData, PongEventData
from .chats import TypingEventData, ChatMessagesDeletedEventData
from .dialogs import DialogDeletedEventData
from .groups import (
    GroupCreatedEventData,
    GroupUpdatedEventData,
    GroupDeletedEventData,
    GroupMembersAddedEventData,
    GroupMemberRemovedEventData,
    GroupMemberRoleUpdatedEventData,
    GroupOwnerChangedEventData,
    GroupJoinedEventData,
    GroupLeavedEventData,
)
from .messages import (
    MessageCreatedEventData,
    MessageUpdatedEventData,
    MessageDeletedEventData,
    SystemMessageCreatedEventData,
)
