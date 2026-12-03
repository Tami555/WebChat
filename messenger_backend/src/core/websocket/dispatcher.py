import logging
from fastapi import WebSocket, WebSocketDisconnect, WebSocketException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.core.database import database_helper
from src.core.websocket.context import WsContext
from src.core.websocket.router import WsRouter
from src.exceptions import BaseAppException, WebSocketCommandTypeNotFoundError
from src.models import Users
from src.schemas import WebSocketCommand, WebSocketEvent, ErrorEventData
from src.schemas.enums import WebSocketEventType

logger = logging.getLogger(__name__)


class WebSocketDispatcher:
    """
    Диспетчер WebSocket-команд: находит маршрут, валидирует данные,
    запускает обработчик в отдельной сессии БД и отправляет ответ
    (ack или error) отправителю.
    """

    def __init__(
        self,
        router: WsRouter,
        session_factory: async_sessionmaker | None = None,
    ):
        self._router = router
        self._session_factory = session_factory or database_helper.session_factory

    async def dispatch(self, raw_data: dict, ws: WebSocket, user: Users) -> None:
        """Обработать одну входящую команду"""
        request_id = self._get_request_id(raw_data)
        try:
            request = WebSocketCommand.model_validate(raw_data)
            route = self._router.get(request.type)
            if route is None:
                raise WebSocketCommandTypeNotFoundError()

            data = route.schema.model_validate(request.data) if route.schema else None
            # Своя сессия на каждую команду
            async with self._session_factory() as session:
                result = await route.handler(
                    WsContext(ws=ws, user=user, session=session), data
                )

        except (WebSocketDisconnect, WebSocketException):
            raise
        except BaseAppException as err:
            await self._send_error(ws, request_id, type(err).__name__, err.message)
            return
        except ValidationError as err:
            first = err.errors()[0] if err.errors() else {}
            field = ".".join(str(part) for part in first.get("loc", ()))
            await self._send_error(
                ws,
                request_id,
                "ValidationError",
                f"Невалидные данные ({field}): {first.get('msg', '')}",
            )
            return
        except Exception:
            logger.exception("Ошибка обработки WebSocket-команды")
            await self._send_error(
                ws, request_id, "InternalError", "Внутренняя ошибка сервера"
            )
            return
        # отправляем ответ подтверждение (ack) отправителю
        if route.ack:
            ack = WebSocketEvent(
                type=WebSocketEventType.ACK, request_id=request_id, data=result
            )
            await ws.send_json(ack.to_dict())

    @staticmethod
    def _get_request_id(raw_data) -> str | None:
        """Получение id запроса из сырых данных (чтобы вернуть его даже при ошибке)"""
        if isinstance(raw_data, dict):
            request_id = raw_data.get("request_id")
            if isinstance(request_id, str):
                return request_id[:64]
        return None

    @staticmethod
    async def _send_error(
        ws: WebSocket, request_id: str | None, code: str, message: str
    ) -> None:
        """Отправка ответа об ошибке (error) отправителю"""
        error = WebSocketEvent(
            type=WebSocketEventType.ERROR,
            request_id=request_id,
            data=ErrorEventData(code=code, message=message),
        )
        await ws.send_json(error.to_dict())
