from src.core.websocket.context import WsContext
from src.core.websocket.router import WsRouter
from src.schemas import DeleteDialogCommandData
from src.schemas.enums import WebSocketCommandType as T
from src.services.websocket import DialogWsService

router = WsRouter()


@router.on(T.DIALOG_DELETE, DeleteDialogCommandData)
async def dialog_delete(ctx: WsContext, data: DeleteDialogCommandData):
    """Удаление диалога"""
    return await DialogWsService.delete_dialog(ctx.user, data, ctx.session)
