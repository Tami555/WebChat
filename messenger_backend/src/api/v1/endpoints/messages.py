from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

import src.api.v1.dependencies as dependencies
from src.core.database import database_helper
from src.models import Users
from src.schemas import (
    MessageCreateRequest,
    MessageUpdateRequest,
    MessageUpdateResponse,
)
from src.services import MessageService

router = APIRouter()


@router.post("/create")
async def create_message(
    message_data: MessageCreateRequest = Depends(
        MessageCreateRequest.create_message_by_form
    ),
    message_file: UploadFile | None = None,
    user: Users = Depends(dependencies.get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
):
    """Создаение сообщения (для разработчиков)"""
    new_message = await MessageService.create_message_for_developers(
        message_data=message_data,
        message_file=message_file,
        user=user,
        session=session,
    )
    return {"status": "created", "message_id": new_message.id}


@router.put(
    "/update",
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
):
    """Изменение сообщения (для разработчиков)"""
    return await MessageService.update_message_for_developers(
        message_data=message_data,
        message_file=message_file,
        user=user,
        session=session,
    )
