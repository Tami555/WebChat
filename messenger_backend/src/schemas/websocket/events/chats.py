from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field

from src.schemas import DeleteChatMessagesResponse
from src.schemas.enums import ChatType


class TypingEventData(BaseModel):
    """Событие печати пользователем в чате"""

    chat_id: UUID
    chat_type: ChatType
    is_typing: bool = True
    username: str
    timestamp: datetime = Field(default_factory=datetime.now)


class ChatMessagesDeletedEventData(DeleteChatMessagesResponse):
    """Событие удаления всех сообщений чата"""

    deleted_by: str  # username
