__all__ = ("root_router",)

from src.core.websocket.router import WsRouter
from .common import router as common_router
from .chats import router as chats_router
from .messages import router as messages_router
from .groups import router as groups_router
from .dialogs import router as dialogs_router

# Главный WS роутер: сюда подключаются роутеры всех сервисов
root_router = WsRouter()
root_router.include(common_router)
root_router.include(chats_router)
root_router.include(messages_router)
root_router.include(groups_router)
root_router.include(dialogs_router)
