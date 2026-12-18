from uuid import UUID
from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

import src.api.v1.dependencies as dependencies
from src.core.database import database_helper
from src.models import Users
from src.schemas import (
    MessageCreateRequest,
    MessageResponse,
    MessageUpdateRequest,
    MessageUpdateResponse,
    DeleteMessageResponse,
)
from src.services import MessageService

router = APIRouter()


@router.post("/create/dev", response_model=MessageResponse)
async def create_message(
    message_data: MessageCreateRequest = Depends(
        MessageCreateRequest.create_message_by_form
    ),
    message_file: UploadFile | None = None,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> MessageResponse:
    """Создаение сообщения (для разработчиков)"""
    return await MessageService.create_message_for_developers(
        message_data=message_data,
        message_file=message_file,
        user=user,
        session=session,
    )


@router.put(
    "/update/dev",
    response_model=MessageUpdateResponse,
    response_model_exclude_unset=True,
)
async def update_message(
    message_data: MessageUpdateRequest = Depends(
        MessageUpdateRequest.update_message_by_form
    ),
    message_file: UploadFile | None = None,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> MessageUpdateResponse:
    """Изменение сообщения (для разработчиков)"""
    return await MessageService.update_message_for_developers(
        message_data=message_data,
        message_file=message_file,
        user=user,
        session=session,
    )


@router.delete("/{message_id}/dev", response_model=DeleteMessageResponse)
async def delete_message(
    message_id: UUID,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> DeleteMessageResponse:
    """Удаление сообщения (для разработчиков)"""
    return await MessageService.delete_message(user, message_id, session)
