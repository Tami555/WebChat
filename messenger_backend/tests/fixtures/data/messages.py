from datetime import datetime
from typing import Dict, Any, Optional
from uuid import UUID

from src.schemas.enums import MessageType, ChatType


DEFAULT_CONTENT = object()  # "content не передан" (в отличие от content=None)


class MessagesDataFactory:
    """Фабрика данных для сообщений"""

    @staticmethod
    def message_data(
        content: str = "Test message content",
        type: str = MessageType.TEXT,
    ) -> Dict[str, Any]:
        """Данные для сообщения"""
        return {
            "type": type,
            "content": content,
            "created_at": datetime.now(),
            "is_edited": False,
        }

    @staticmethod
    def create_message_data(
        chat_type: ChatType,
        content: Optional[str] = DEFAULT_CONTENT,
        message_type: str = MessageType.TEXT,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Данные для создания сообщения (по умолчанию сообщение типа TEXT).
        Если content не указан: у стикера его нет, у остальных типов - тестовый текст.
        """
        if content is DEFAULT_CONTENT:
            content = None if message_type == MessageType.STICKER else "Test message content"
        data = {
            "chat_type": chat_type,
            "message_type": message_type,
            "content": content,
            "created_at": datetime.now().isoformat(),
        }
        data.update(kwargs)
        return data

    @staticmethod
    def update_message_data(message_id: UUID, **kwargs) -> Dict[str, Any]:
        """Данные для редактирования сообщения"""
        data = {"id": str(message_id)}
        data.update(kwargs)
        return data

    @staticmethod
    def message_status_data(is_read: bool = False) -> Dict[str, Any]:
        """Данные для статуса сообщения"""
        return {
            "is_read": is_read,
            "read_at": datetime.now() if is_read else None,
        }

    @staticmethod
    def create_message_custom(**kwargs) -> Dict[str, Any]:
        """Создание кастомного сообщения"""
        defaults = MessagesDataFactory.message_data()
        defaults.update(kwargs)
        return defaults
