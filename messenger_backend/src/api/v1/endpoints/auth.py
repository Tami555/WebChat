from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas import (
    RegistrationUserRequest,
    LoginUserRequest,
    TokenRequest,
    TokenResponse,
    TokenVerifyResponse,
    PhoneVerificationRequest,
    VerificationCodeResponse,
)
from src.core.database import database_helper
from src.services import AuthService

router = APIRouter()


@router.post("/register", response_model=VerificationCodeResponse)
async def register_request(
    user_data: RegistrationUserRequest,
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> VerificationCodeResponse:
    """Запрос на регистрацию: Отправляет код верификации на телефон"""
    return await AuthService.request_registration(session, user_data)


@router.post("/verify-registration", response_model=TokenResponse)
async def complete_registration(
    verification_data: PhoneVerificationRequest,
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> TokenResponse:
    """Завершение регистрации: Подтверждение кода и создание пользователя"""
    return await AuthService.complete_registration(session, verification_data)


@router.post("/login", response_model=VerificationCodeResponse)
async def login_request(
    user_data: LoginUserRequest,
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> VerificationCodeResponse:
    """Запрос на вход: Отправляет код верификации на телефон"""
    return await AuthService.request_login(session, user_data)


@router.post("/verify-login", response_model=TokenResponse)
async def complete_login(
    verification_data: PhoneVerificationRequest,
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> TokenResponse:
    """Завершение входа: Подтверждение кода и выдача токенов"""
    return await AuthService.complete_login(session, verification_data)


@router.post("/refresh", response_model=TokenResponse, response_model_exclude_none=True)
async def get_new_tokens(
    credentials: TokenRequest,
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> TokenResponse:
    """Генерация нового access токена по refresh токену"""
    return await AuthService.new_access_by_refresh(credentials.token, session)


@router.post("/verify", response_model=TokenVerifyResponse)
async def verify_tokens(credentials: TokenRequest) -> TokenVerifyResponse:
    """Проверка валидности access токена"""
    return await AuthService.verify_access_token(credentials.token)
