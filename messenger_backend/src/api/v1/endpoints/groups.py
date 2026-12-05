from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, UploadFile

import src.api.v1.dependencies as dependencies
from src.core.database import database_helper
from src.models import Users
from src.schemas import (
    ShortGroupResponse,
    GroupResponse,
    CreateGroupWithMembersRequest,
    ChatResponse,
    UpdateGroupRequest,
    UpdateGroupResponse,
    DeleteGroupResponse,
    AddGroupMembersRequest,
    AddGroupMembersResponse,
    RemoveGroupMembersResponse,
    UpdateMemberRoleRequest,
    UpdateMemberRoleResponse,
    TransferOwnershipRequest,
    TransferOwnershipResponse,
    JoinGroupResponse,
    LeaveGroupResponse,
)
from src.services import GroupService

router = APIRouter()


@router.get("/chats", response_model=list[ChatResponse])
async def get_group_chats(
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> list[ChatResponse]:
    """Получить все чаты-групп пользователя"""
    return await GroupService.get_groups_by_user(user=user, session=session)


@router.post("/create/dev", response_model=ShortGroupResponse)
async def create_group(
    data: CreateGroupWithMembersRequest = Depends(
        CreateGroupWithMembersRequest.create_group_by_form
    ),
    avatar: UploadFile | None = None,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> ShortGroupResponse:
    """Создать группу с участниками (для разработчиков)"""
    return await GroupService.create_group(
        creator=user,
        create_group_data=data,
        avatar=avatar,
        session=session,
    )


@router.get("/{group_id}", response_model=GroupResponse)
async def get_group_by_id(
    group_id: UUID,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> GroupResponse:
    """Получить полную информацию о группе по id"""
    return await GroupService.get_group_detail(user.id, group_id, session)


# добавить avatar_url и avatar_delete
@router.patch("/{group_id}/dev", response_model=UpdateGroupResponse)
async def update_group_info(
    group_id: UUID,
    data: UpdateGroupRequest,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> UpdateGroupResponse:
    """Редактировать название, описание и приватность группы (для разработчиков)"""
    return await GroupService.update_group_info(
        user=user,
        group_id=group_id,
        update_data=data,
        session=session,
    )


@router.delete("/{group_id}/dev", response_model=DeleteGroupResponse)
async def delete_group(
    group_id: UUID,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> DeleteGroupResponse:
    """Полностью удалить группу (для разработчиков)"""
    return await GroupService.delete_group(user, group_id, session)


@router.post("/{group_id}/members/dev", response_model=AddGroupMembersResponse)
async def add_group_members(
    group_id: UUID,
    data: AddGroupMembersRequest,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> AddGroupMembersResponse:
    """Добавить участников в группу (для разработчиков)"""
    return await GroupService.add_members(user, group_id, data, session)


@router.delete(
    "/{group_id}/members/{target_user_id}/dev",
    response_model=RemoveGroupMembersResponse,
)
async def remove_group_member(
    group_id: UUID,
    target_user_id: UUID,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> RemoveGroupMembersResponse:
    """Удалить участника из группы (для разработчиков)"""
    return await GroupService.remove_member(user, group_id, target_user_id, session)


@router.put(
    "/{group_id}/members/{target_user_id}/role/dev",
    response_model=UpdateMemberRoleResponse,
)
async def update_group_member_role(
    group_id: UUID,
    target_user_id: UUID,
    data: UpdateMemberRoleRequest,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> UpdateMemberRoleResponse:
    """Изменить роль участника группы (для разработчиков)"""
    return await GroupService.update_member_role(
        user, group_id, target_user_id, data, session
    )


@router.post("/{group_id}/join/dev", response_model=JoinGroupResponse)
async def join_group(
    group_id: UUID,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> JoinGroupResponse:
    """Присоединиться к публичной группе (для разработчиков)"""
    return await GroupService.join_public_group(user, group_id, session)


@router.delete("/{group_id}/leave/dev", response_model=LeaveGroupResponse)
async def leave_group(
    group_id: UUID,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> LeaveGroupResponse:
    """Выйти из группы (для разработчиков)"""
    return await GroupService.leave_group(user, group_id, session)


@router.post("/{group_id}/transfer-owner/dev", response_model=TransferOwnershipResponse)
async def transfer_group_ownership(
    group_id: UUID,
    data: TransferOwnershipRequest,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> TransferOwnershipResponse:
    """Передать права создателя группы другому участнику (для разработчиков)"""
    return await GroupService.transfer_ownership(
        user=user,
        group_id=group_id,
        data=data,
        session=session,
    )
