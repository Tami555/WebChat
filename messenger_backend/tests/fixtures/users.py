"""Фикстуры пользователей, токенов и авторизованных клиентов"""

import pytest

from tests.fixtures.core import make_client


async def create_user(test_db, user_data: dict):
    """Создает пользователя в БД (если его там еще нет) и возвращает его"""
    from src.crud.users import UserCRUD
    from src.schemas import CreateUserRequest

    async with test_db.session_factory() as session:
        existing = await UserCRUD.get_user_by_phone(user_data["phone"], session)
        if existing:
            return existing
        return await UserCRUD.create_user(
            CreateUserRequest(
                username=user_data["username"],
                phone=user_data["phone"],
                last_seen=user_data["last_seen"],
            ),
            session,
        )


# ПОЛЬЗОВАТЕЛИ
@pytest.fixture
async def created_user_1(test_db):
    """Пользователь-1 в БД"""
    from tests.fixtures.data import UserDataFactory

    return await create_user(test_db, UserDataFactory.user_1())


@pytest.fixture
async def created_user_2(test_db):
    """Пользователь-2 в БД"""
    from tests.fixtures.data import UserDataFactory

    return await create_user(test_db, UserDataFactory.user_2())


@pytest.fixture
async def created_user_3(test_db):
    """Пользователь-3 в БД"""
    from tests.fixtures.data import UserDataFactory

    return await create_user(test_db, UserDataFactory.user_3())


# ТОКЕНЫ
@pytest.fixture
async def auth_tokens_user_1(created_user_1):
    """JWT токены пользователя-1"""
    from src.services import AuthService

    return AuthService.create_tokens_by_user(created_user_1)


@pytest.fixture
async def auth_tokens_user_2(created_user_2):
    """JWT токены пользователя-2"""
    from src.services import AuthService

    return AuthService.create_tokens_by_user(created_user_2)


@pytest.fixture
async def auth_tokens_user_3(created_user_3):
    """JWT токены пользователя-3"""
    from src.services import AuthService

    return AuthService.create_tokens_by_user(created_user_3)


# АВТОРИЗОВАННЫЕ HTTP-КЛИЕНТЫ
def _bearer(tokens) -> dict:
    return {"Authorization": f"Bearer {tokens.access_token}"}


@pytest.fixture
async def auth_client_user_1(auth_tokens_user_1):
    """Авторизованный HTTP-клиент: пользователь-1"""
    async with make_client(headers=_bearer(auth_tokens_user_1)) as auth_client:
        yield auth_client


@pytest.fixture
async def auth_client_user_2(auth_tokens_user_2):
    """Авторизованный HTTP-клиент: пользователь-2"""
    async with make_client(headers=_bearer(auth_tokens_user_2)) as auth_client:
        yield auth_client


@pytest.fixture
async def auth_client_user_3(auth_tokens_user_3):
    """Авторизованный HTTP-клиент: пользователь-3"""
    async with make_client(headers=_bearer(auth_tokens_user_3)) as auth_client:
        yield auth_client
