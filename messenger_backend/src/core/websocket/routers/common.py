from src.core.websocket.context import WsContext
from src.core.websocket.router import WsRouter
from src.schemas import PongEventData
from src.schemas.enums import WebSocketCommandType

router = WsRouter()


@router.on(WebSocketCommandType.PING)
async def ping(ctx: WsContext, data: None):
    """Ping (keep-alive) сервера"""
    return PongEventData()
