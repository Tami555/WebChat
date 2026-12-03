import datetime

from src.core.websocket.context import WsContext
from src.core.websocket.router import WsRouter
from src.schemas import MessageCreateCommandData, MessageUpdateCommandData
from src.schemas.enums import WebSocketCommandType
from src.services.websocket import MessageWsService

router = WsRouter()


@router.on(WebSocketCommandType.MESSAGE_CREATE, MessageCreateCommandData)
async def create_message(ctx: WsContext, data: MessageCreateCommandData):
    """Создание сообщения"""
    data.created_at = datetime.datetime.now()
    return await MessageWsService.create_message(ctx.user, data, ctx.session)


@router.on(WebSocketCommandType.MESSAGE_UPDATE, MessageUpdateCommandData)
async def update_message(ctx: WsContext, data: MessageUpdateCommandData):
    """Редактирование сообщения"""
    return await MessageWsService.update_message(ctx.user, data, ctx.session)
