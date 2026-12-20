from enum import StrEnum as PyEnum


class WebSocketCommandType(PyEnum):
    """Типы WebSocket-кадров от клиента к серверу (команды)"""

    # Общие
    PING = "ping"  # Ping запрос на проверку

    # Чаты
    JOIN_CHAT = "join_chat"  # Вход в чат
    LEAVE_CHAT = "leave_chat"  # Выход из чата
    TYPING = "typing"  # Статус печатания сообщения в чате
    CHAT_MESSAGES_DELETE = "chat_messages_delete"  # Удалить все сообщения чата

    # Сообщения
    MESSAGE_CREATE = "message_create"  # Создать сообщение
    MESSAGE_UPDATE = "message_update"  # Изменить сообщение
    MESSAGE_DELETE = "message_delete"  # Удалить сообщение

    # Диалоги
    DIALOG_DELETE = "dialog_delete"  # Удалить диалог

    # Группы
    GROUP_CREATE = "group_create"  # Создать группу
    GROUP_UPDATE = "group_update"  # Изменить группу (текст, аватарка)
    GROUP_DELETE = "group_delete"  # Удалить группу
    GROUP_MEMBERS_ADD = "group_members_add"  # Добавить участников
    GROUP_MEMBER_REMOVE = "group_member_remove"  # Исключить участника
    GROUP_MEMBER_ROLE_UPDATE = "group_member_role_update"  # Изменить роль участника
    GROUP_JOIN = "group_join"  # Вступить в публичную группу
    GROUP_LEAVE = "group_leave"  # Выйти из группы
    GROUP_TRANSFER_OWNER = "group_transfer_owner"  # Передать права создателя
