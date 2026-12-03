from pydantic import model_validator

from src.schemas import (
    UpdateGroupRequest,
    AddGroupMembersRequest,
    UpdateMemberRoleRequest,
    TransferOwnershipRequest,
    CreateGroupWithMembersRequest,
    GroupIdRequest,
    GroupMemberIdRequest,
)


class CreateGroupCommandData(CreateGroupWithMembersRequest):
    """Команда создания группы"""


class UpdateGroupCommandData(GroupIdRequest, UpdateGroupRequest):
    """
    Команда изменение группы: текстовые поля и/или аватарка:
    avatar_url - ссылка на уже загруженный по http файл, avatar_delete - удалить
    """

    avatar_url: str | None = None
    avatar_delete: bool = False

    @model_validator(mode="after")
    def check_avatar(self):
        if self.avatar_url is not None and self.avatar_delete:
            raise ValueError("Нельзя одновременно задать и удалить аватарку")
        return self

    @property
    def text_fields(self) -> dict:
        """Переданные текстовые поля (то, что реально нужно изменить)"""
        return self.model_dump(
            include={"title", "description", "is_private"}, exclude_unset=True
        )


class DeleteGroupCommandData(GroupIdRequest):
    """Команда удаления группы"""


class AddGroupMembersCommandData(GroupIdRequest, AddGroupMembersRequest):
    """Команда добавления участников в группу"""


class RemoveMemberCommandData(GroupMemberIdRequest):
    """Команда удаления участника из группы"""


class UpdateMemberRoleCommandData(GroupMemberIdRequest, UpdateMemberRoleRequest):
    """Команда изменения роли участника группы"""


class TransferOwnershipCommandData(GroupIdRequest, TransferOwnershipRequest):
    """Команда передачи прав создателя группы"""


class JoinGroupCommandData(GroupIdRequest):
    """Команда входа в группу"""


class LeaveGroupCommandData(GroupIdRequest):
    """Команда выхода из группы"""
