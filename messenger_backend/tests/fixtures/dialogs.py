"""Фикстуры диалогов"""

import pytest


async def create_dialog(test_db, creator, interlocutor):
    """Создает диалог между двумя пользователями"""
    from src.crud.dialogs import DialogCRUD

    async with test_db.session_factory() as session:
        return await DialogCRUD.create_dialog(
            creator_id=creator.id,
            interlocutor_id=interlocutor.id,
            session=session,
        )


@pytest.fixture
async def created_dialog_user1_user2(test_db, created_user_1, created_user_2):
    """Диалог между пользователем 1 и пользователем 2"""
    return await create_dialog(test_db, created_user_1, created_user_2)


@pytest.fixture
async def created_dialog_user1_user3(test_db, created_user_1, created_user_3):
    """Диалог между пользователем 1 и пользователем 3"""
    return await create_dialog(test_db, created_user_1, created_user_3)
