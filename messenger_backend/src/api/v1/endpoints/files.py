from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, UploadFile, Response
from urllib.parse import quote

from src.api.v1.dependencies import get_current_user
from src.core.database import database_helper
from src.models import Users
from src.schemas import (
    UploadMessageFileRequest,
    DownloadMessageFileRequest,
    ShortGroupResponse,
    FileURLResponse,
    AvatarURLResponse
)
from src.services import MessageService, GroupService

router = APIRouter()


@router.post("/messages/upload_file", response_model=FileURLResponse)
async def upload_message_file(
    upload_file: UploadFile,
    upload_data: UploadMessageFileRequest = Depends(
        UploadMessageFileRequest.upload_message_file_by_form
    ),
    user: Users = Depends(get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> FileURLResponse:
    """Загрузка файла сообщения"""
    return await MessageService.upload_message_file(
        upload_data=upload_data,
        upload_file=upload_file,
        user=user,
        session=session,
    )


@router.post("/messages/download_file")
async def download_message_file(
    download_data: DownloadMessageFileRequest,
    user: Users = Depends(get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> Response:
    """Скачивание файла сообщения"""
    content, content_type, filename = await MessageService.download_message_file(
        download_data=download_data,
        user=user,
        session=session,
    )
    encoded_filename = quote(filename, encoding="utf-8")
    return Response(
        content=content,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{encoded_filename}"'},
    )


@router.post("/groups/{group_id}/avatar/upload", response_model=AvatarURLResponse)
async def upload_group_avatar(
    group_id: UUID,
    avatar: UploadFile,
    user: Users = Depends(get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
) -> AvatarURLResponse:
    """
    Загрузить файл аватарки группы (только админ), НЕ меняя саму группу.
    Дальше клиент отправляет ws-команду group_update с полученным avatar_url.
    """
    return await GroupService.upload_group_avatar(
        user=user,
        group_id=group_id,
        avatar=avatar,
        session=session,
    )


# избавиться от этого т.к это будет в обновлении группы : avatar_url и avatar_delete (как сообщение)
@router.put("/groups/{group_id}/avatar/dev", response_model=ShortGroupResponse)
async def update_group_avatar(
    group_id: UUID,
    avatar: UploadFile,
    user: Users = Depends(get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
):
    """Загрузить и сразу установить аватарку группы (для разработчиков)"""
    return await GroupService.update_group_avatar(
        user=user,
        group_id=group_id,
        avatar=avatar,
        session=session,
    )


@router.delete("/groups/{group_id}/avatar/dev", response_model=ShortGroupResponse)
async def delete_group_avatar(
    group_id: UUID,
    user: Users = Depends(get_current_user),
    session: AsyncSession = Depends(database_helper.create_scoped_session),
):
    """Удалить аватарку группы (для разработчиков)"""
    return await GroupService.delete_group_avatar(
        user=user,
        group_id=group_id,
        session=session,
    )
