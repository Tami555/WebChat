import logging
from fastapi import (
    WebSocket,
    APIRouter,
    Depends,
    WebSocketDisconnect,
    WebSocketException,
)

from src.models import Users
from src.api.v1.dependencies import get_current_user_ws
from src.core.websocket import websocket_manager
from src.core.websocket.dispatcher import WebSocketDispatcher
from src.core.websocket.routers import root_router
from src.schemas import WebSocketEvent, ErrorEventData
from src.schemas.enums import WebSocketEventType

logger = logging.getLogger(__name__)

router = APIRouter()
dispatcher = WebSocketDispatcher(root_router)


@router.websocket("/connect")
async def create_connection(
    ws: WebSocket,
    user: Users = Depends(get_current_user_ws),
) -> None:
    """WebSocket соединение для чата"""
    sender_username = user.username

    try:
        await websocket_manager.connect(username=sender_username, websocket=ws)

        while True:
            try:
                raw_data = await ws.receive_json()
                await dispatcher.dispatch(raw_data, ws, user)

            except (WebSocketDisconnect, WebSocketException):
                break
            except Exception:
                # Сюда попадает, например, невалидный JSON от клиента
                # (ошибки самих команд диспетчер обрабатывает сам)
                logger.exception("Ошибка WebSocket")
                error = WebSocketEvent(
                    type=WebSocketEventType.ERROR,
                    data=ErrorEventData(
                        code="BadRequest", message="Некорректное сообщение"
                    ),
                )
                await ws.send_json(error.to_dict())
    except (WebSocketDisconnect, WebSocketException) as e:
        logger.exception("Ошибка WebSocket:", exc_info=e)
        logger.info("Пользователь %s отключен", sender_username)
    finally:
        await websocket_manager.disconnect(sender_username)
