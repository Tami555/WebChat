"""Фикстуры сообщений и статусов чтения (создаются напрямую через CRUD)"""

from datetime import datetime
import pytest


async def create_message(
    test_db,
    sender,
    *,
    dialog=None,
    group=None,
    content: str = "Test message content",
    message_type=None,
    set_last: bool = True,
    **fields,
):
    """
    Создает сообщение в диалоге или группе (ровно одно из dialog/group).
    set_last=True - сообщение становится последним в чате.
    """
    from src.crud import MessageCRUD, DialogCRUD, GroupCRUD
    from src.models.messages import Messages
    from src.schemas.enums import MessageType
    from tests.fixtures.data import MessagesDataFactory

    assert (dialog is None) != (group is None), "Нужен либо dialog, либо group"
    message_data = MessagesDataFactory.message_data(
        content=content, type=message_type or MessageType.TEXT
    )
    message_data.update(fields)  # fields переопределяют значения по умолчанию
    message = Messages(
        sender_id=sender.id,
        dialog_id=dialog.id if dialog is not None else None,
        group_id=group.id if group is not None else None,
        **message_data,
    )
    async with test_db.session_factory() as session:
        created = await MessageCRUD.create_message(message, session)
        if set_last:
            if dialog is not None:
                await DialogCRUD.set_last_message(dialog, created, session)
            else:
                await GroupCRUD.set_last_message(group, created, session)
        return created


async def create_statuses(test_db, message, *, read=(), not_read=()):
    """Создает статусы чтения сообщения: read - прочитали, not_read - не прочитали"""
    from src.crud.messages import MessageCRUD

    async with test_db.session_factory() as session:
        await MessageCRUD.create_message_statuses(
            message_id=message.id,
            read_users_ids=[user.id for user in read],
            not_read_users_ids=[user.id for user in not_read],
            read_at=datetime.now(),
            session=session,
        )


# СООБЩЕНИЯ
@pytest.fixture
async def created_message_in_dialog_1_2(
    test_db, created_user_1, created_dialog_user1_user2
):
    """Сообщение в диалоге, от 1-го пользователя ко 2-му"""
    return await create_message(
        test_db,
        created_user_1,
        dialog=created_dialog_user1_user2,
        content="Hello from user 1 to user 2!",
    )


@pytest.fixture
async def created_message_with_reply_message_in_dialog_1_2(
    test_db, created_user_1,  created_dialog_user1_user2, created_message_in_dialog_1_2
):
    """Сообщение в диалоге, от 1-го пользователя ко 2-му с ответным сообщением"""
    return await create_message(
        test_db,
        created_user_1,
        dialog=created_dialog_user1_user2,
        content="Hello from user 1 to user 2 with Reply!",
        reply_message=created_message_in_dialog_1_2
    )


@pytest.fixture
async def created_message_in_group_1_2_3(
    test_db, created_user_1, created_group_user1_user2_user3
):
    """Сообщение в группе пользователей 1, 2, 3 от пользователя 1"""
    return await create_message(
        test_db,
        created_user_1,
        group=created_group_user1_user2_user3,
        content="Hello from user 1 in group!",
    )


@pytest.fixture
async def created_message_in_private_group(
    test_db, created_user_1, created_private_group_user1_user3
):
    """Сообщение-картинка в приватной группе (для проверки media)"""
    from src.schemas.enums import MessageType

    return await create_message(
        test_db,
        created_user_1,
        group=created_private_group_user1_user3,
        content="Message with media",
        message_type=MessageType.IMAGE,
        file_url="/test/media/image.jpg",
    )


@pytest.fixture
async def created_multiple_messages_in_dialog_1_2(
    test_db, created_user_1, created_user_2, created_dialog_user1_user2
):
    """3 сообщения в диалоге от 1-го пользователя ко 2-му (все непрочитанные)"""
    messages = []
    for i in range(3):
        message = await create_message(
            test_db,
            created_user_1,
            dialog=created_dialog_user1_user2,
            content=f"Message {i + 1} from user 1 to user 2!",
        )
        await create_statuses(test_db, message, not_read=[created_user_2])
        messages.append(message)
    return messages


@pytest.fixture
async def created_multiple_messages_in_group_1_2_3(
    test_db, created_user_1, created_user_2, created_group_user1_user2_user3
):
    """3 сообщения в группе от 1-го пользователя (все непрочитанные для 2-го)"""
    messages = []
    for i in range(3):
        message = await create_message(
            test_db,
            created_user_1,
            group=created_group_user1_user2_user3,
            content=f"Group message {i + 1}!",
        )
        await create_statuses(test_db, message, not_read=[created_user_2])
        messages.append(message)
    return messages


# СТАТУСЫ СООБЩЕНИЙ
@pytest.fixture
async def created_read_message_statuses_in_dialog_1_2(
    test_db, created_message_in_dialog_1_2, created_user_2
):
    """Сообщение в диалоге: прочитано пользователем 2"""
    await create_statuses(test_db, created_message_in_dialog_1_2, read=[created_user_2])
    return created_message_in_dialog_1_2


@pytest.fixture
async def created_not_read_message_statuses_in_dialog_1_2(
    test_db, created_message_in_dialog_1_2, created_user_2
):
    """Сообщение в диалоге: НЕ прочитано пользователем 2"""
    await create_statuses(
        test_db, created_message_in_dialog_1_2, not_read=[created_user_2]
    )
    return created_message_in_dialog_1_2


@pytest.fixture
async def created_read_message_statuses_in_group_1_2_3(
    test_db, created_message_in_group_1_2_3, created_user_2, created_user_3
):
    """Сообщение в группе: прочитано пользователями 2 и 3"""
    await create_statuses(
        test_db, created_message_in_group_1_2_3, read=[created_user_2, created_user_3]
    )
    return created_message_in_group_1_2_3


@pytest.fixture
async def created_not_read_message_statuses_in_group_1_2_3(
    test_db, created_message_in_group_1_2_3, created_user_2, created_user_3
):
    """Сообщение в группе: НЕ прочитано пользователями 2 и 3"""
    await create_statuses(
        test_db,
        created_message_in_group_1_2_3,
        not_read=[created_user_2, created_user_3],
    )
    return created_message_in_group_1_2_3
