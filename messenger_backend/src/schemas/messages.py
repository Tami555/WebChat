import datetime
from uuid import UUID
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, model_validator
from fastapi import Form

from .enums import MessageType, ChatType
from .users import ShortUserResponse
from .sticker import ShortStickerResponse, StickerResponse


class MessageIdRequest(BaseModel):
    """Схема запроса сообщения по id"""

    message_id: UUID


class ShortMessageResponse(BaseModel):
    """Схема сообщения (не полная)"""

    id: UUID
    sender: ShortUserResponse | None = None
    type: MessageType = MessageType.TEXT
    created_at: datetime.datetime
    content: str | None = None
    sticker: ShortStickerResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(ShortMessageResponse):
    """Схема сообщения"""

    file_url: str | None = None
    sticker: StickerResponse | None = None
    reply_message: ShortMessageResponse | None = None
    is_edited: bool

    model_config = ConfigDict(from_attributes=True)


class MessagesPageResponse(BaseModel):
    """Страница сообщений чата (курсорная пагинация)"""

    items: list[MessageResponse]  # всегда от новых к старым
    has_more_before: bool  # есть ещё более старые сообщения
    has_more_after: bool  # есть ещё более новые сообщения


class MessageCreateRequest(BaseModel):
    """Схема создания сообщения"""

    chat_id: UUID
    chat_type: ChatType
    message_type: MessageType
    content: str | None = Field(default=None, min_length=1, max_length=4000)
    sticker_id: UUID | None = None
    reply_message_id: UUID | None = None
    file_url: str | None = None
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.now)

    @staticmethod
    def create_message_by_form(
        chat_id: UUID = Form(...),
        chat_type: ChatType = Form(...),
        message_type: MessageType = Form(...),
        content: str | None = Form(default=None),
        sticker_id: UUID | None = Form(default=None),
        reply_message_id: UUID | None = Form(default=None),
        file_url: str | None = Form(default=None),
        created_at: datetime.datetime = Form(...),
    ) -> "MessageCreateRequest":
        return MessageCreateRequest(
            chat_id=chat_id,
            chat_type=chat_type,
            message_type=message_type,
            content=content,
            sticker_id=sticker_id,
            reply_message_id=reply_message_id,
            file_url=file_url,
            created_at=created_at,
        )


class MessageUpdateRequest(BaseModel):
    """Схема редактирования сообщения"""

    id: UUID
    content: str | None = Field(default=None, min_length=1, max_length=4000)
    content_delete: bool | None = None
    reply_message_id: UUID | None = None
    reply_message_delete: bool | None = None
    sticker_id: UUID | None = None
    file_url: str | None = None
    file_delete: bool | None = None

    @staticmethod
    def update_message_by_form(
        id: UUID = Form(...),
        content: str | None = Form(default=None),
        content_delete: bool | None = Form(default=None),
        reply_message_id: UUID | None = Form(default=None),
        reply_message_delete: bool | None = Form(default=None),
        sticker_id: UUID | None = Form(default=None),
        file_url: str | None = Form(default=None),
        file_delete: bool | None = Form(default=None),
    ) -> "MessageUpdateRequest":
        return MessageUpdateRequest(
            id=id,
            content=content,
            content_delete=content_delete,
            reply_message_id=reply_message_id,
            reply_message_delete=reply_message_delete,
            sticker_id=sticker_id,
            file_url=file_url,
            file_delete=file_delete,
        )

    @model_validator(mode="after")
    def check_delete_flags(self):
        """Проверка, что флаги *_delete должны быть либо True либо None"""
        for field in ["content_delete", "reply_message_delete", "file_delete"]:
            val = getattr(self, field)
            if val is False:
                setattr(self, field, None)
        return self


class MessageUpdateResponse(BaseModel):
    """Ответ на редактирование сообщения"""

    id: UUID
    chat_id: UUID
    changes: dict[str, Any]  # только изменившиеся поля


class DeleteMessageResponse(MessageIdRequest):
    """Ответ на удаление сообщения"""

    chat_id: UUID
    chat_type: ChatType
    deleted_at: datetime.datetime


class SystemMessageResponse(BaseModel):
    """Схема системного сообщения"""

    type: MessageType = MessageType.SYSTEM
    content: str
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class SystemMessageCreateRequest(BaseModel):
    """Схема создания системного сообщения"""

    chat_id: UUID
    chat_type: ChatType
    content: str
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.now)
