from uuid import UUID
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Users, Groups, Messages
from src.crud import GroupCRUD, UserCRUD, ChatCRUD
from src.schemas import (
    ChatResponse,
    CreateGroupWithMembersRequest,
    GroupResponse,
    ShortGroupResponse,
    ShortUserInGroupResponse,
    UserInGroupResponse,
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
    MediaResponse,
    AvatarURLResponse
)
from src.schemas.enums import MessageType, ChatType, GroupMemberRole, AvailableMediaType
from src.exceptions import (
    CreatorIsNotMemberError,
    RecurringMembersError,
    UserNotFoundError,
    GroupNotFoundError,
    UserIsNotGroupMemberError,
    UserIsNotGroupAdminError,
    MemberAlreadyExistsError,
    CannotModifyGroupCreatorError,
    GroupMemberNotFoundError,
    GroupIsPrivateError,
    UserIsNotGroupCreatorError,
    AlreadyGroupCreatorError,
    EmptyGroupUpdateError,
    ContradictoryGroupUpdateError
)
from src.services.files import GroupFileService
from src.services.user_service import UserService


class GroupService:
    """Сервис групповых чатов"""

    @staticmethod
    async def get_group_by_id(group_id: UUID, session: AsyncSession) -> Groups:
        """Получение группы по id"""
        group = await GroupCRUD.get_group_by_id(group_id, session)
        if group is None:
            raise GroupNotFoundError()
        return group

    @staticmethod
    async def get_group_with_members(group_id: UUID, session: AsyncSession) -> Groups:
        """Получение группы с участниками"""
        group = await GroupCRUD.get_group_with_members(group_id, session)
        if group is None:
            raise GroupNotFoundError()
        return group

    @staticmethod
    async def check_user_in_group_members(
        user_id: UUID, group_id: UUID, session: AsyncSession
    ) -> bool:
        """Проверка, что пользователь является участником группы"""
        # проверка, что группа существует
        await GroupService.get_group_by_id(group_id, session)
        # проверка, является ли пользователь участником группы
        if not await GroupCRUD.check_member_group(
            group_id=group_id, user_id=user_id, session=session
        ):
            raise UserIsNotGroupMemberError()
        return True

    @staticmethod
    async def check_user_is_admin(
        user_id: UUID, group: Groups, session: AsyncSession
    ) -> None:
        """Проверка, что пользователь является админом группы"""
        is_admin = await GroupCRUD.check_admin_group(group.id, user_id, session)
        if not is_admin:
            raise UserIsNotGroupAdminError()

    @staticmethod
    async def get_group_members_username(
        group_id: UUID, session: AsyncSession
    ) -> set[str]:
        """Получение username-участников группы"""
        group = await GroupService.get_group_with_members(group_id, session)
        return {member.member.username for member in group.group_members}

    @staticmethod
    async def update_group_last_message(
        group_id: UUID,
        last_message: Messages,
        session: AsyncSession,
    ) -> None:
        """Обновление последнего сообщения в группе"""
        group = await GroupService.get_group_by_id(group_id, session)
        await GroupCRUD.set_last_message(group, last_message, session)

    @staticmethod
    async def get_groups_by_user(
        user: Users, session: AsyncSession
    ) -> list[ChatResponse]:
        """Получение всех групп, в которых состоит пользователь"""
        groups = await GroupCRUD.groups_by_user(user_id=user.id, session=session)
        chats = []
        for group in groups:
            unread_count = await ChatCRUD.unread_count_message_by_chat(
                group_id=group.id, user_id=user.id, session=session
            )
            chat = ChatResponse(
                id=group.id,
                title=group.title,
                avatar_url=group.avatar_url,
                last_message=group.last_message,
                unread_count_message=unread_count,
            )
            chats.append(chat)
        return chats

    @staticmethod
    async def create_group(
        creator: Users,
        create_group_data: CreateGroupWithMembersRequest,
        avatar: UploadFile | None,
        session: AsyncSession,
    ) -> ShortGroupResponse:
        """Создание группы с участниками"""
        group_data = create_group_data.model_dump(exclude={"members"})
        group_data["created_by"] = creator.id

        # проверка, что создателя нет в участниках
        if creator.id in create_group_data.members:
            raise CreatorIsNotMemberError()
        # проверка, что все участники уникальны
        if len(create_group_data.members) != len(set(create_group_data.members)):
            raise RecurringMembersError()
        # проверка, что все участники (id) существуют
        if not await UserCRUD.check_users_exist(session, create_group_data.members):
            raise UserNotFoundError()

        new_group = await GroupCRUD.create_group(
            creator_id=creator.id,
            group_data=group_data,
            members_list=create_group_data.members,
            session=session,
        )

        # Сохраняем аву, если передана
        if avatar is not None:
            saved_url = await GroupFileService.save_avatar(
                group_id=new_group.id,
                avatar=avatar,
            )
            new_group = await GroupCRUD.update_group_avatar_url(
                group=new_group,
                avatar_url=saved_url,
                session=session,
            )
        return ShortGroupResponse.model_validate(new_group)

    @staticmethod
    async def get_group_detail(
        user_id: UUID, group_id: UUID, session: AsyncSession
    ) -> GroupResponse:
        """Получение полной информации о группе (без медиа)"""
        group = await GroupService.get_group_with_members(group_id, session)
        if group.is_private:
            await GroupService.check_user_in_group_members(user_id, group_id, session)

        members = []
        for m in group.group_members:
            members.append(
                UserInGroupResponse(
                    id=m.member.id,
                    username=m.member.username,
                    avatar_url=m.member.avatar_url,
                    is_creator=m.member.id == group.created_by,
                    is_online=m.member.is_online,
                    last_seen=m.member.last_seen,
                    role=m.role,
                )
            )
        return GroupResponse(
            id=group.id,
            title=group.title,
            is_private=group.is_private,
            description=group.description,
            avatar_url=group.avatar_url,
            created_at=group.created_at,
            members=members,
        )

    @staticmethod
    async def get_group_media(
        user_id: UUID,
        group_id: UUID,
        media_type: AvailableMediaType,
        page: int,
        limit: int,
        session: AsyncSession,
    ) -> MediaResponse:
        """Получение медиа группы с пагинацией"""
        group = await GroupService.get_group_by_id(group_id, session)

        if group.is_private:
            await GroupService.check_user_in_group_members(user_id, group_id, session)

        media_list, count = await GroupCRUD.get_group_media(
            group_id=group_id,
            media_type=MessageType(media_type.value),
            page=page,
            limit=limit,
            session=session,
        )

        return MediaResponse(items=media_list, total=count, page=page, limit=limit)

    @staticmethod
    async def update_group(
        user: Users,
        group_id: UUID,
        update_data: UpdateGroupRequest,
        session: AsyncSession,
    ) -> UpdateGroupResponse:
        """Обновление группы (админ)"""

        # проверка на пустые обновления
        if not update_data.model_dump(exclude_none=True):
            raise EmptyGroupUpdateError()

        # противоречия
        if update_data.avatar_url is not None and update_data.avatar_delete:
            raise ContradictoryGroupUpdateError()

        group = await GroupService.get_group_by_id(group_id, session)
        await GroupService.check_user_is_admin(user.id, group, session)

        changes = {}
        if update_data.avatar_url is not None:
            GroupFileService.ensure_avatar_belongs_to_group(
                group_id, update_data.avatar_url
            )

            new_avatar = update_data.avatar_url
            avatar_changed = group.avatar_url != new_avatar

            if avatar_changed:
                old_avatar = group.avatar_url
                group.avatar_url = new_avatar
                changes["avatar_url"] = new_avatar
                if old_avatar:
                    await GroupFileService.delete_avatar(old_avatar)

        elif group.avatar_url and update_data.avatar_delete:
            await GroupFileService.delete_avatar(group.avatar_url)
            group.avatar_url = None
            changes["avatar_url"] = None

        update_dict = update_data.model_dump(exclude={"avatar_url", "avatar_delete"}, exclude_unset=True)
        for field, value in update_dict.items():
            if getattr(group, field) != update_dict.get(field):
                setattr(group, field, value)
                changes[field] = value

        if not changes:
            raise EmptyGroupUpdateError()

        await GroupCRUD.update_group(group, session)
        return UpdateGroupResponse(group_id=group_id, changes=changes)

    @staticmethod
    async def upload_group_avatar(
        user: Users,
        group_id: UUID,
        avatar: UploadFile,
        session: AsyncSession,
    ) -> AvatarURLResponse:
        """
        Загрузка файла аватарки группы БЕЗ привязки к группе (только админ)
        Привязка выполняется отдельно: ws-командой group_update с avatar_url
        """
        group = await GroupService.get_group_by_id(group_id, session)
        await GroupService.check_user_is_admin(user.id, group, session)

        avatar_url = await GroupFileService.save_avatar(group.id, avatar)
        return AvatarURLResponse(avatar_url=avatar_url)

    @staticmethod
    async def update_group_avatar(
        user: Users,
        group_id: UUID,
        avatar: UploadFile,
        session: AsyncSession,
    ) -> AvatarURLResponse:
        """Обновление аватарки группы: загрузить и установить (только админ)"""
        group = await GroupService.get_group_by_id(group_id, session)
        await GroupService.check_user_is_admin(user.id, group, session)

        # Сначала сохраняем новую, потом удаляем старую
        old_avatar = group.avatar_url
        new_avatar = await GroupFileService.save_avatar(
            group_id=group.id,
            avatar=avatar,
        )
        await GroupCRUD.update_group_avatar_url(group, new_avatar, session)
        if old_avatar and old_avatar != new_avatar:
            await GroupFileService.delete_avatar(old_avatar)
        return AvatarURLResponse(avatar_url=new_avatar)

    @staticmethod
    async def delete_group(
        user: Users,
        group_id: UUID,
        session: AsyncSession,
    ) -> DeleteGroupResponse:
        """Полное удаление группы (только создатель)"""
        from src.services.chat_service import ChatService

        group = await GroupService.get_group_by_id(group_id, session)
        # Проверка на создателя
        if group.created_by != user.id:
            raise UserIsNotGroupCreatorError()

        # Удаляем все сообщения и файлы
        deleted_msgs = await ChatService.delete_all_messages_in_chat(
            chat_id=group_id,
            chat_type=ChatType.GROUP,
            session=session,
        )
        # Удаляем аву группы
        if group.avatar_url:
            await GroupFileService.delete_avatar(group.avatar_url)

        # Удаляем группу
        await GroupCRUD.delete_group(group_id, session)
        return DeleteGroupResponse(group_id=group_id, deleted_messages=deleted_msgs)

    @staticmethod
    async def add_members(
        user: Users,
        group_id: UUID,
        data: AddGroupMembersRequest,
        session: AsyncSession,
    ) -> AddGroupMembersResponse:
        """Добавление участников (только админ). Возвращает добавленных пользователей"""
        group = await GroupService.get_group_with_members(group_id, session)
        await GroupService.check_user_is_admin(user.id, group, session)
        # Проверяем, что пользователи существуют
        await UserService.check_users_exist(data.members, session)

        # Фильтруем тех, кто уже в группе
        existing_members = {m.user_id for m in group.group_members}
        for uid in data.members:
            if uid in existing_members:
                raise MemberAlreadyExistsError(uid)

        members = await UserService.get_users_by_ids(data.members, session)
        await GroupCRUD.add_members(group_id, data.members, session)
        return AddGroupMembersResponse(members=members)

    @staticmethod
    async def remove_member(
        user: Users,
        group_id: UUID,
        target_user_id: UUID,
        session: AsyncSession,
    ) -> RemoveGroupMembersResponse:
        """Удаление участника (только админ). Возвращает удаленного пользователя"""
        group = await GroupService.get_group_by_id(group_id, session)
        await GroupService.check_user_is_admin(user.id, group, session)

        # Проверяем, есть ли такой участник
        target_member = await GroupCRUD.get_group_member(
            group_id, target_user_id, session
        )
        if not target_member:
            raise GroupMemberNotFoundError()

        # Защита создателя
        if target_user_id == group.created_by:
            raise CannotModifyGroupCreatorError()

        removed_user = await UserService.get_user_by_id(target_user_id, session)
        await GroupCRUD.remove_member(group_id, target_user_id, session)
        return RemoveGroupMembersResponse(group_id=group_id, user=removed_user)

    @staticmethod
    async def update_member_role(
        user: Users,
        group_id: UUID,
        target_user_id: UUID,
        data: UpdateMemberRoleRequest,
        session: AsyncSession,
    ) -> UpdateMemberRoleResponse:
        """Изменение роли участника (только админ). Возвращает пользователя"""
        group = await GroupService.get_group_by_id(group_id, session)
        await GroupService.check_user_is_admin(user.id, group, session)

        target_member = await GroupCRUD.get_group_member(
            group_id, target_user_id, session
        )
        if not target_member:
            raise GroupMemberNotFoundError()

        # Защита создателя
        if target_user_id == group.created_by:
            raise CannotModifyGroupCreatorError()

        await GroupCRUD.update_member_role(group_id, target_user_id, data.role, session)

        user = await UserService.get_user_by_id(target_user_id, session)
        user_response = ShortUserInGroupResponse(
            username=user.username, role=target_member.role
        )

        return UpdateMemberRoleResponse(group_id=group_id, user=user_response)

    @staticmethod
    async def join_public_group(
        user: Users,
        group_id: UUID,
        session: AsyncSession,
    ) -> JoinGroupResponse:
        """Самостоятельное присоединение к публичной группе"""
        group = await GroupService.get_group_with_members(group_id, session)
        if group.is_private:
            raise GroupIsPrivateError()

        # Проверка, что ещё не в группе
        existing = await GroupCRUD.get_group_member(group_id, user.id, session)
        if existing:
            raise MemberAlreadyExistsError()

        await GroupCRUD.add_members(group_id, [user.id], session)
        return JoinGroupResponse(group_id=group_id)

    @staticmethod
    async def leave_group(
        user: Users,
        group_id: UUID,
        session: AsyncSession,
    ) -> LeaveGroupResponse:
        """Самостоятельный выход из группы"""
        group = await GroupService.get_group_by_id(group_id, session)

        member = await GroupCRUD.get_group_member(group_id, user.id, session)
        if not member:
            raise UserIsNotGroupMemberError()

        # Защита создателя
        if user.id == group.created_by:
            raise CannotModifyGroupCreatorError()

        await GroupCRUD.remove_member(group_id, user.id, session)
        return LeaveGroupResponse(group_id=group_id)

    @staticmethod
    async def transfer_ownership(
        user: Users,
        group_id: UUID,
        data: TransferOwnershipRequest,
        session: AsyncSession,
    ) -> TransferOwnershipResponse:
        """Передача прав создателя группы. Возвращает (группа, новый создатель)"""
        group = await GroupService.get_group_by_id(group_id, session)

        if group.created_by != user.id:
            raise UserIsNotGroupCreatorError()

        # Проверка: нельзя передать права самому себе
        if data.new_owner_id == user.id:
            raise AlreadyGroupCreatorError()

        # Проверка: новый создатель — участник группы
        new_member = await GroupCRUD.get_group_member(
            group_id, data.new_owner_id, session
        )
        if not new_member:
            raise GroupMemberNotFoundError()

        # Передача прав
        await GroupCRUD.transfer_ownership(
            group=group,
            new_owner_id=data.new_owner_id,
            session=session,
        )
        # Роль нового создателя - админ
        await GroupCRUD.update_member_role(
            group_id=group_id,
            user_id=data.new_owner_id,
            new_role=GroupMemberRole.ADMIN,
            session=session,
        )

        new_creator_user = await UserService.get_user_by_id(data.new_owner_id, session)
        return TransferOwnershipResponse(
            group_id=group_id,
            old_owner_username=user.username,
            new_owner_username=new_creator_user.username,
        )
