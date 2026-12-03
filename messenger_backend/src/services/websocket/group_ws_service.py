from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import EmptyGroupUpdateError
from src.models import Users
from src.schemas import (
    # запросы
    CreateGroupWithMembersRequest,
    UpdateGroupRequest,
    SystemMessageCreateRequest,
    # ответы
    ShortGroupResponse,
    AddGroupMembersResponse,
    RemoveGroupMembersResponse,
    UpdateGroupResponse,
    DeleteGroupResponse,
    UpdateMemberRoleResponse,
    TransferOwnershipResponse,
    JoinGroupResponse,
    LeaveGroupResponse,
    # события
    WebSocketEvent,
    GroupCreatedEventData,
    GroupUpdatedEventData,
    GroupDeletedEventData,
    GroupMembersAddedEventData,
    GroupMemberRemovedEventData,
    GroupMemberRoleUpdatedEventData,
    GroupOwnerChangedEventData,
    GroupJoinedEventData,
    GroupLeavedEventData,
    # команды
    CreateGroupCommandData,
    UpdateGroupCommandData,
    DeleteGroupCommandData,
    AddGroupMembersCommandData,
    RemoveMemberCommandData,
    UpdateMemberRoleCommandData,
    JoinGroupCommandData,
    LeaveGroupCommandData,
    TransferOwnershipCommandData,
)
from src.schemas.enums import ChatType, WebSocketEventType as E
from src.services.group_service import GroupService
from src.services.websocket.broadcaster import Broadcaster
from src.services.websocket.message_ws_service import MessageWsService


class GroupWsService:
    """WebSocket-сервис групп"""

    @staticmethod
    async def _system_message(
        group_id: UUID, content: str, session: AsyncSession
    ) -> None:
        """Системное сообщение в группу (сохраняется в БД и рассылается)"""
        await MessageWsService.create_system_message(
            SystemMessageCreateRequest(
                chat_id=group_id, chat_type=ChatType.GROUP, content=content
            ),
            session,
        )

    @staticmethod
    async def _notify_members(
        group_id: UUID, event: WebSocketEvent, session: AsyncSession, sender: Users
    ) -> None:
        """Разослать событие всем текущим участникам группы, кроме инициатора"""
        await Broadcaster.to_chat(
            group_id,
            ChatType.GROUP,
            event,
            session,
            sender_username=sender.username,
        )

    @staticmethod
    async def create_group(
        creator: Users,
        data: CreateGroupCommandData,
        session: AsyncSession,
    ) -> ShortGroupResponse:
        """Создать группу, разослать участникам"""
        group = await GroupService.create_group(
            creator=creator,
            create_group_data=CreateGroupWithMembersRequest(**data.model_dump()),
            avatar=None,
            session=session,
        )
        members = await GroupService.get_group_members_username(group.id, session)

        event = WebSocketEvent(
            type=E.GROUP_CREATED,
            data=GroupCreatedEventData(group=group, created_by=creator.username),
        )
        await Broadcaster.to_users(
            members,
            event,
            sender_username=creator.username,
        )
        return group

    @staticmethod
    async def update_group(
        user: Users, data: UpdateGroupCommandData, session: AsyncSession
    ) -> UpdateGroupResponse:
        """
        Изменить группу: текстовые поля и/или аватарку (по ссылке на уже
        загруженный по http файл или удалить), разослать участникам только измененния
        """
        text_fields = data.text_fields
        if not text_fields and data.avatar_url is None and not data.avatar_delete:
            raise EmptyGroupUpdateError()

        group_response = None
        changed = {}
        if text_fields:
            group_response = await GroupService.update_group_info(
                user=user,
                group_id=data.group_id,
                update_data=UpdateGroupRequest(**text_fields),
                session=session,
            )
        if data.avatar_url is not None:
            await GroupService.set_group_avatar_url(
                user, data.group_id, data.avatar_url, session
            )
            changed["avatar_url"] = data.avatar_url
        elif data.avatar_delete:
            await GroupService.delete_group_avatar(user, data.group_id, session)
            changed["avatar_url"] = None

        if group_response is not None:
            group_response.changes.update(changed)
        else:
            group_response = UpdateGroupResponse(
                group_id=data.group_id,
                changes=changed,
            )

        event = WebSocketEvent(
            type=E.GROUP_UPDATED,
            data=GroupUpdatedEventData(
                **group_response.model_dump(),
                updated_by=user.username,
            ),
        )
        await GroupWsService._notify_members(data.group_id, event, session, user)
        return group_response

    @staticmethod
    async def delete_group(
        user: Users, data: DeleteGroupCommandData, session: AsyncSession
    ) -> DeleteGroupResponse:
        """Удалить группу, разослать участникам"""
        # Участников нужно узнать ДО удаления
        audience = await GroupService.get_group_members_username(data.group_id, session)
        response = await GroupService.delete_group(user, data.group_id, session)
        event = WebSocketEvent(
            type=E.GROUP_DELETED,
            data=GroupDeletedEventData(
                group_id=data.group_id, deleted_by=user.username
            ),
        )
        await Broadcaster.to_users(audience, event, sender_username=user.username)
        return response

    @staticmethod
    async def add_members(
        user: Users, data: AddGroupMembersCommandData, session: AsyncSession
    ) -> AddGroupMembersResponse:
        """Добавить участников. Новые получают группу, старые - список новых участников"""
        response = await GroupService.add_members(user, data.group_id, data, session)
        group = await GroupService.get_group_by_id(data.group_id, session)

        new_members = {new_user.username for new_user in response.members}
        all_members = await GroupService.get_group_members_username(
            data.group_id, session
        )
        old_members = all_members - new_members

        # Старым участникам
        added_data = GroupMembersAddedEventData(
            group_id=data.group_id, members=response.members, added_by=user.username
        )
        await Broadcaster.to_users(
            old_members,
            WebSocketEvent(type=E.GROUP_MEMBERS_ADDED, data=added_data),
            sender_username=user.username,
        )

        # Новым участникам
        await Broadcaster.to_users(
            new_members,
            WebSocketEvent(
                type=E.GROUP_MEMBERS_ADDED,
                data=GroupMembersAddedEventData(
                    group_id=data.group_id, added_by=user.username, group=group
                ),
            ),
        )

        # системные сообщения
        for user in new_members:
            await GroupWsService._system_message(
                data.group_id, f"{user} добавлен(а) в группу", session
            )

        return response

    @staticmethod
    async def remove_member(
        user: Users, data: RemoveMemberCommandData, session: AsyncSession
    ) -> RemoveGroupMembersResponse:
        """Исключить участника. Событие получают все, включая исключенного"""
        audience = await GroupService.get_group_members_username(data.group_id, session)
        response = await GroupService.remove_member(
            user, data.group_id, data.user_id, session
        )
        event = WebSocketEvent(
            type=E.GROUP_MEMBER_REMOVED,
            data=GroupMemberRemovedEventData(
                **response.model_dump(),
                removed_by=user.username,
            ),
        )
        await Broadcaster.to_users(audience, event, sender_username=user.username)
        await GroupWsService._system_message(
            data.group_id, f"{response.user.username} исключен(а) из группы", session
        )
        return response

    @staticmethod
    async def update_member_role(
        user: Users, data: UpdateMemberRoleCommandData, session: AsyncSession
    ) -> UpdateMemberRoleResponse:
        """Изменить роль участника, разослать участникам"""
        response = await GroupService.update_member_role(
            user, data.group_id, data.user_id, data, session
        )
        event = WebSocketEvent(
            type=E.GROUP_MEMBER_ROLE_UPDATED,
            data=GroupMemberRoleUpdatedEventData(
                **response.model_dump(),
                updated_by=user.username,
            ),
        )
        await GroupWsService._notify_members(data.group_id, event, session, user)
        return response

    @staticmethod
    async def join_group(
        user: Users, data: JoinGroupCommandData, session: AsyncSession
    ) -> JoinGroupResponse:
        """Вступить в публичную группу, разослать участникам"""
        response = await GroupService.join_public_group(user, data.group_id, session)

        event = WebSocketEvent(
            type=E.GROUP_JOINED,
            data=GroupJoinedEventData(
                group_id=data.group_id,
                joined_username=user.username,
            ),
        )
        await GroupWsService._notify_members(data.group_id, event, session, user)
        await GroupWsService._system_message(
            data.group_id, f"{user.username} присоединился(ась) к группе", session
        )
        return response

    @staticmethod
    async def leave_group(
        user: Users, data: LeaveGroupCommandData, session: AsyncSession
    ) -> LeaveGroupResponse:
        """Выйти из группы, разослать участникам"""
        audience = await GroupService.get_group_members_username(data.group_id, session)
        response = await GroupService.leave_group(user, data.group_id, session)

        event = WebSocketEvent(
            type=E.GROUP_LEAVED,
            data=GroupLeavedEventData(
                group_id=data.group_id, leaved_username=user.username
            ),
        )
        await Broadcaster.to_users(audience, event, sender_username=user.username)
        await GroupWsService._system_message(
            data.group_id, f"{user.username} покинул(а) группу", session
        )
        return response

    @staticmethod
    async def transfer_ownership(
        user: Users, data: TransferOwnershipCommandData, session: AsyncSession
    ) -> TransferOwnershipResponse:
        """Передать права создателя группы, разослать участникам"""
        response = await GroupService.transfer_ownership(
            user=user, group_id=data.group_id, data=data, session=session
        )
        event = WebSocketEvent(
            type=E.GROUP_OWNER_CHANGED,
            data=GroupOwnerChangedEventData(**response.model_dump()),
        )
        await GroupWsService._notify_members(data.group_id, event, session, user)
        await GroupWsService._system_message(
            data.group_id,
            f"{user.username} передал(а) права создателя группы пользователю {response.new_owner_username}",
            session,
        )
        return response
