from src.core.websocket.context import WsContext
from src.core.websocket.router import WsRouter
from src.schemas import (
    CreateGroupCommandData,
    UpdateGroupCommandData,
    DeleteGroupCommandData,
    AddGroupMembersCommandData,
    RemoveMemberCommandData,
    UpdateMemberRoleCommandData,
    TransferOwnershipCommandData,
    JoinGroupCommandData,
    LeaveGroupCommandData,
)
from src.schemas.enums import WebSocketCommandType as T
from src.services.websocket import GroupWsService

router = WsRouter()


@router.on(T.GROUP_CREATE, CreateGroupCommandData)
async def group_create(ctx: WsContext, data: CreateGroupCommandData):
    """Создание группы"""
    return await GroupWsService.create_group(ctx.user, data, ctx.session)


@router.on(T.GROUP_UPDATE, UpdateGroupCommandData)
async def group_update(ctx: WsContext, data: UpdateGroupCommandData):
    """Редактирование группы"""
    return await GroupWsService.update_group(ctx.user, data, ctx.session)


@router.on(T.GROUP_DELETE, DeleteGroupCommandData)
async def group_delete(ctx: WsContext, data: DeleteGroupCommandData):
    """Удаление группы"""
    return await GroupWsService.delete_group(ctx.user, data, ctx.session)


@router.on(T.GROUP_MEMBERS_ADD, AddGroupMembersCommandData)
async def group_members_add(ctx: WsContext, data: AddGroupMembersCommandData):
    """Добавление участников в группу"""
    return await GroupWsService.add_members(ctx.user, data, ctx.session)


@router.on(T.GROUP_MEMBER_REMOVE, RemoveMemberCommandData)
async def group_member_remove(ctx: WsContext, data: RemoveMemberCommandData):
    """Удаление участника из группы"""
    return await GroupWsService.remove_member(ctx.user, data, ctx.session)


@router.on(T.GROUP_MEMBER_ROLE_UPDATE, UpdateMemberRoleCommandData)
async def group_member_role_update(ctx: WsContext, data: UpdateMemberRoleCommandData):
    """Изменение роли участника группы"""
    return await GroupWsService.update_member_role(ctx.user, data, ctx.session)


@router.on(T.GROUP_JOIN, JoinGroupCommandData)
async def group_join(ctx: WsContext, data: JoinGroupCommandData):
    """Вход в публичную группу"""
    return await GroupWsService.join_group(ctx.user, data, ctx.session)


@router.on(T.GROUP_LEAVE, LeaveGroupCommandData)
async def group_leave(ctx: WsContext, data: LeaveGroupCommandData):
    """Выход из группы"""
    return await GroupWsService.leave_group(ctx.user, data, ctx.session)


@router.on(T.GROUP_TRANSFER_OWNER, TransferOwnershipCommandData)
async def group_transfer_owner(ctx: WsContext, data: TransferOwnershipCommandData):
    """Передача прав создателя группы другому участнику"""
    return await GroupWsService.transfer_ownership(ctx.user, data, ctx.session)
