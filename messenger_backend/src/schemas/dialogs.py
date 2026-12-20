import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict

from .users import ShortUserResponse


class DialogIdRequest(BaseModel):
    """Схема запроса диалога по id"""

    dialog_id: UUID


class CreateDialogRequest(BaseModel):
    """Схема создания диалога"""

    interlocutor: UUID  # собеседник (user2)


class DialogDetailResponse(BaseModel):
    """Схема диалога (подробная)"""

    user1: ShortUserResponse
    user2: ShortUserResponse
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)


class DeleteDialogResponse(DialogIdRequest):
    """Схема ответа на удаление диалога"""

    deleted_messages: int  # количество удаленных сообщений
