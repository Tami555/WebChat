from enum import StrEnum as PyEnum


class WebSocketEventType(PyEnum):
    """Типы WebSocket-кадров от сервера к клиенту (события)"""

    # Ответы отправителю команды
    ACK = "ack"  # Команда выполнена
    ERROR = "error"  # Команда не выполнена

    # События чатов
    TYPING = "typing"  # Кто-то печатает
    CHAT_MESSAGES_DELETED = "chat_messages_deleted"  # Все сообщения чата удалены

    # События сообщений
    MESSAGE_CREATED = "message_created"  # Новое сообщение
    MESSAGE_UPDATED = "message_updated"  # Сообщение изменено
    MESSAGE_DELETED = "message_deleted"  # Сообщение удалено
    SYSTEM_MESSAGE_CREATED = "system_message_created"  # Новое системное сообщение

    # События диалогов
    DIALOG_DELETED = "dialog_deleted"  # Диалог удален собеседником

    # События групп (рассылаются участникам)
    GROUP_CREATED = "group_created"
    GROUP_UPDATED = "group_updated"
    GROUP_DELETED = "group_deleted"
    GROUP_MEMBERS_ADDED = "group_members_added"
    GROUP_MEMBER_REMOVED = "group_member_removed"
    GROUP_MEMBER_ROLE_UPDATED = "group_member_role_updated"
    GROUP_JOINED = "group_joined"  # участник вступил сам
    GROUP_LEAVED = "group_leaved"  # участник вышел сам
    GROUP_OWNER_CHANGED = "group_owner_changed"
