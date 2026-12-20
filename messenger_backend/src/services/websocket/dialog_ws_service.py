from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Users
from src.schemas import (
    DeleteDialogCommandData,
    DeleteDialogResponse,
    DialogDeletedEventData,
    WebSocketEvent,
)
from src.schemas.enums import WebSocketEventType as E
from src.services import DialogService
from src.services.websocket.broadcaster import Broadcaster


class DialogWsService:
    """WebSocket-сервис диалогов: действие + рассылка собеседнику"""

    @staticmethod
    async def delete_dialog(
        user: Users, data: DeleteDialogCommandData, session: AsyncSession
    ) -> DeleteDialogResponse:
        """Удалить диалог, сообщить об этом собеседнику"""
        # Собеседников нужно узнать ДО удаления
        audience = await DialogService.get_dialog_interlocutors_username(
            data.dialog_id, session
        )
        response = await DialogService.delete_dialog(user, data.dialog_id, session)
        event = WebSocketEvent(
            type=E.DIALOG_DELETED,
            data=DialogDeletedEventData(
                dialog_id=data.dialog_id, deleted_by=user.username
            ),
        )
        await Broadcaster.to_users(audience, event, sender_username=user.username)
        return response
