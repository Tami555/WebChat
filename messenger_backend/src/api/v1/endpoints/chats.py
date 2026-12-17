from uuid import UUID
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, Query

import src.api.v1.dependencies as dependencies
from src.core.database import database_helper
from src.models import Users
from src.schemas import (
    AllChatsResponse,
    MessagesPageResponse,
    MediaResponse,
    DeleteChatMessagesResponse,
)
from src.services import ChatService
from src.schemas.enums import ChatType, AvailableMediaType

router = APIRouter()


@router.get("/", response_model=AllChatsResponse)
async def get_user_chats(
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> AllChatsResponse:
    """Получить все чаты пользователя (группы и диалоги)"""
    return await ChatService.get_all_chats(user=user, session=session)


@router.get("/{chat_id}/messages", response_model=MessagesPageResponse)
async def get_chat_messages(
    chat_id: UUID,
    chat_type: Annotated[ChatType, Query],
    before: Annotated[UUID | None, Query()] = None,
    after: Annotated[UUID | None, Query()] = None,
    around: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(gt=0, le=100)] = 50,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> MessagesPageResponse:
    """
    Получить сообщения чата (курсорная пагинация), от новых к старым
    Без курсора - самые новые. Курсор - id сообщения, можно передать один из:
    before (старше него), after (новее него), around (окно вокруг него)
    """
    return await ChatService.get_messages_by_chat(
        user_id=user.id,
        chat_id=chat_id,
        chat_type=chat_type,
        limit=limit,
        before=before,
        after=after,
        around=around,
        session=session,
    )


@router.get("/{chat_id}/media", response_model=MediaResponse)
async def get_chat_media(
    chat_id: UUID,
    chat_type: Annotated[ChatType, Query(...)],
    media_type: Annotated[
        AvailableMediaType, Query(alias="type")
    ] = AvailableMediaType.IMAGE,
    page: Annotated[int, Query(gt=0)] = 1,
    limit: Annotated[int, Query(gt=0, le=100)] = 50,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> MediaResponse:
    """Получить медиа-файлы чата с пагинацией"""
    return await ChatService.get_chat_media(
        user_id=user.id,
        chat_id=chat_id,
        chat_type=chat_type,
        media_type=media_type,
        page=page,
        limit=limit,
        session=session,
    )


@router.delete("/{chat_id}/messages/dev", response_model=DeleteChatMessagesResponse)
async def delete_chat_messages(
    chat_id: UUID,
    chat_type: Annotated[ChatType, Query],
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> DeleteChatMessagesResponse:
    """Удалить все сообщения чата (для разработчиков)"""
    return await ChatService.delete_chat_messages(user, chat_id, chat_type, session)
