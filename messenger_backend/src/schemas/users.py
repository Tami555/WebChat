import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from pydantic_extra_types.phone_numbers import PhoneNumber

from src.schemas.auth import RegistrationUserRequest
from src.schemas.enums import GroupMemberRole


class ShortUserResponse(BaseModel):
    """Схема пользователя (не полная)"""

    username: str
    avatar_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UserResponse(ShortUserResponse):
    """Схема пользователя"""

    phone: PhoneNumber
    first_name: str | None
    bio: str | None
    birthday: datetime.datetime | None
    last_seen: datetime.datetime | None
    created_at: datetime.datetime | None


class CreateUserRequest(RegistrationUserRequest):
    """Схема создания пользователя"""

    last_seen: datetime.datetime | None


class ShortUserInGroupResponse(BaseModel):
    """Схема пользователя в контексте группы (не полная)"""

    username: str
    role: GroupMemberRole

    model_config = ConfigDict(from_attributes=True)


class UserInGroupResponse(ShortUserInGroupResponse):
    """Схема пользователя в контексте группы"""

    id: UUID
    avatar_url: str | None = None
    is_online: bool
    is_creator: bool
    last_seen: datetime.datetime

    model_config = ConfigDict(from_attributes=True)
