"""Фикстуры групп (создаются напрямую через CRUD, без обращения к API)"""

import pytest


async def create_group(
    test_db,
    creator,
    members: list,
    *,
    title: str = "Test Group",
    description: str = "Test group description",
    is_private: bool = False,
    avatar_url: str | None = None,
):
    """Создает группу: creator - админ-создатель, members - обычные участники"""
    from src.crud.groups import GroupCRUD
    from tests.fixtures.data import GroupsDataFactory

    group_data = GroupsDataFactory.group_data(
        title=title, description=description, is_private=is_private
    )
    group_data["created_by"] = creator.id
    if avatar_url is not None:
        group_data["avatar_url"] = avatar_url

    async with test_db.session_factory() as session:
        return await GroupCRUD.create_group(
            creator_id=creator.id,
            group_data=group_data,
            members_list=[member.id for member in members],
            session=session,
        )


@pytest.fixture
async def created_group_user1_user2_user3(
    test_db, created_user_1, created_user_2, created_user_3
):
    """Группа: пользователь 1 (создатель, админ), участники 2 и 3"""
    return await create_group(
        test_db, created_user_1, [created_user_2, created_user_3]
    )


@pytest.fixture
async def created_group_user1_user3(test_db, created_user_1, created_user_3):
    """ПУБЛИЧНАЯ группа: пользователь 1 (админ) и участник 3"""
    return await create_group(test_db, created_user_1, [created_user_3])


@pytest.fixture
async def created_private_group_user1_user3(test_db, created_user_1, created_user_3):
    """ПРИВАТНАЯ группа: пользователь 1 (админ) и участник 3"""
    return await create_group(
        test_db,
        created_user_1,
        [created_user_3],
        title="Private Group",
        description="Private group desc",
        is_private=True,
    )


@pytest.fixture
async def created_group_with_avatar(test_db, created_user_1, created_user_2):
    """Группа с аватаркой (запись в БД есть, самого файла нет)"""
    return await create_group(
        test_db,
        created_user_1,
        [created_user_2],
        title="Group With Avatar",
        avatar_url="avatars/groups/fake_existing_avatar.jpg",
    )


@pytest.fixture
async def group_with_roles(test_db, created_user_1, created_user_2, created_user_3):
    """
    Группа, где:
    - пользователь 1 - создатель (главный админ)
    - пользователь 2 - назначенный админ
    - пользователь 3 - простой участник
    """
    from src.models import GroupMembers
    from src.schemas.enums import GroupMemberRole

    group = await create_group(test_db, created_user_1, [], title="Roles Group")
    async with test_db.session_factory() as session:
        session.add(
            GroupMembers(
                group_id=group.id, user_id=created_user_2.id, role=GroupMemberRole.ADMIN
            )
        )
        session.add(
            GroupMembers(
                group_id=group.id,
                user_id=created_user_3.id,
                role=GroupMemberRole.MEMBER,
            )
        )
        await session.commit()
    return group


@pytest.fixture
async def group_with_avatar_and_messages(test_db, created_user_1, created_user_3):
    """Публичная группа с аватаркой и тремя сообщениями (для теста удаления)"""
    from src.crud.messages import MessageCRUD
    from src.models.messages import Messages

    group = await create_group(
        test_db,
        created_user_1,
        [created_user_3],
        title="To Delete",
        avatar_url="avatars/groups/fake_avatar.jpg",
    )
    async with test_db.session_factory() as session:
        for i in range(3):
            message = Messages(
                sender_id=created_user_1.id,
                group_id=group.id,
                content=f"Test message {i}",
                file_url=(
                    f"user_files/chats/{group.id}/file/test_{i}.txt" if i == 0 else None
                ),
            )
            await MessageCRUD.create_message(message, session)
    return group
