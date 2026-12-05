import datetime
from uuid import UUID
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from fastapi import Form

from src.schemas import UserInGroupResponse, ShortUserResponse, ShortUserInGroupResponse
from src.schemas.enums import GroupMemberRole


class GroupIdRequest(BaseModel):
    """Схема запроса группы по id"""

    group_id: UUID


class GroupMemberIdRequest(GroupIdRequest):
    """Схема запроса участника группы по id"""

    user_id: UUID


class CreateGroupWithMembersRequest(BaseModel):
    """Схема создания группы с участниками"""

    title: str = Field(min_length=1, max_length=100)
    description: str | None = None
    is_private: bool
    members: list[UUID] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, v: str) -> str:
        """Проверка, что название не должено быть пустым"""
        if not v.strip():
            raise ValueError("Название не может быть пустым")
        return v

    @staticmethod
    def create_group_by_form(
        title: str = Form(...),
        description: str | None = Form(default=None),
        is_private: bool = Form(...),
        members: list[UUID] = Form(default=[]),
    ) -> "CreateGroupWithMembersRequest":

        return CreateGroupWithMembersRequest(
            title=title, description=description, is_private=is_private, members=members
        )


class ShortGroupResponse(BaseModel):
    """Схема группы (краткая)"""

    id: UUID
    title: str
    avatar_url: str | None = None
    is_private: bool

    model_config = ConfigDict(from_attributes=True)


class GroupResponse(ShortGroupResponse):
    """Схема группы (полная)"""

    description: str | None = None
    created_at: datetime.datetime
    members: list[UserInGroupResponse]


class UpdateGroupRequest(BaseModel):
    """Схема редактирования группы"""

    title: str | None = Field(default=None, max_length=100)
    description: str | None = None
    is_private: bool | None = None
    avatar_url: str | None = None
    avatar_delete: bool | None = None

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v):
        """Проверка, что название не должено быть пустым"""
        if v is not None and not v.strip():
            raise ValueError("Название не может быть пустым")
        return v

    @model_validator(mode="after")
    def check_not_nullable_fields(self):
        """Проверка, что название и приватность можно изменить, но нельзя "очистить" (null)"""
        for field in ("title", "is_private", "avatar_url"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"Поле {field} не может быть null")
        return self
    
    @model_validator(mode="after")
    def check_delete_flag(self):
        """Проверка, что флаг avatar_delete должн быть либо True либо None"""
        field = "avatar_delete"
        if getattr(self, field) is False:
            setattr(self, field, None)
        return self


class UpdateGroupResponse(GroupIdRequest):
    """Схема ответа на редактирование группы"""

    changes: dict[str, Any]  # только изменившиеся поля


class DeleteGroupResponse(GroupIdRequest):
    """Схема ответа на удаление группы"""

    deleted_messages: int  # количество удаленных сообщений


class AddGroupMembersRequest(BaseModel):
    """Схема добавления участников в группу"""

    members: list[UUID]


class AddGroupMembersResponse(BaseModel):
    """Схема ответа добавления участников в группу"""

    members: list[ShortUserResponse]  #  только новые добавленные


class RemoveGroupMembersResponse(GroupIdRequest):
    """Схема ответа исключения участника из группы"""

    user: ShortUserResponse


class UpdateMemberRoleRequest(BaseModel):
    """Схема изменения роли участника"""

    role: GroupMemberRole


class UpdateMemberRoleResponse(GroupIdRequest):
    """Схема ответа изменения роли участника"""

    user: ShortUserInGroupResponse


class TransferOwnershipRequest(BaseModel):
    """Схема передачи прав создателя группы"""

    new_owner_id: UUID


class TransferOwnershipResponse(GroupIdRequest):
    """Схема ответа передачи прав создателя группы"""

    old_owner_username: str
    new_owner_username: str


class JoinGroupResponse(GroupIdRequest):
    """Ответ на успешный вход в публичную группу."""

    joined_at: datetime.datetime = Field(default_factory=datetime.datetime.now)


class LeaveGroupResponse(GroupIdRequest):
    """Ответ на успешный выход из группы"""

    leaved_at: datetime.datetime = Field(default_factory=datetime.datetime.now)
