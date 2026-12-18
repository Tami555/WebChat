from uuid import UUID
from pydantic import BaseModel

from .messages import ShortMessageResponse
from .enums import ChatType


class ChatRequest(BaseModel):
    """Схема запроса чата"""

    chat_id: UUID
    chat_type: ChatType


class ChatResponse(BaseModel):
    """Схема чата"""

    id: UUID
    title: str
    avatar_url: str | None
    last_message: ShortMessageResponse | None
    unread_count_message: int


class DeleteChatMessagesResponse(ChatRequest):
    """Схема ответа на удаление всех сообщений чата"""

    deleted_messages: int  # количество удаленных сообщений


class AllChatsResponse(BaseModel):
    """Схема чатов всех типов"""

    dialogs: list[ChatResponse]
    groups: list[ChatResponse]


class MediaResponse(BaseModel):
    """Схема для медиа чата"""

    items: list[str]
    total: int
    page: int
    limit: int
