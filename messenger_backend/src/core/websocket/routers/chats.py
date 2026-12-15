from src.core.websocket.context import WsContext
from src.core.websocket.router import WsRouter
from src.schemas import (
    JoinChatCommandData,
    TypingCommandData,
    DeleteChatMessagesCommandData,
)
from src.schemas.enums import WebSocketCommandType
from src.services.websocket import ChatWsService

router = WsRouter()


@router.on(WebSocketCommandType.JOIN_CHAT, JoinChatCommandData)
async def join_chat(ctx: WsContext, data: JoinChatCommandData):
    """Вход в чат (быть в сети чата)"""
    await ChatWsService.join_to_chat(ctx.user, data, ctx.session)


@router.on(WebSocketCommandType.LEAVE_CHAT)
async def leave_chat(ctx: WsContext, data: None):
    """Выход из чата (выйти из сети)"""
    ChatWsService.leave_chat(ctx.user)


@router.on(WebSocketCommandType.TYPING, TypingCommandData, ack=False)
async def typing(ctx: WsContext, data: TypingCommandData):
    """Статус печатания"""
    await ChatWsService.broadcast_typing_status(ctx.user, data, ctx.session)


@router.on(WebSocketCommandType.CHAT_MESSAGES_DELETE, DeleteChatMessagesCommandData)
async def delete_chat_messages(ctx: WsContext, data: DeleteChatMessagesCommandData):
    """Удаление всех сообщений чата"""
    return await ChatWsService.delete_chat_messages(ctx.user, data, ctx.session)
