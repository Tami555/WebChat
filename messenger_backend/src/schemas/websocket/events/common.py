from datetime import datetime
from pydantic import BaseModel, Field


class ErrorEventData(BaseModel):
    """Событие не выполненении команды (ошибки)"""

    code: str
    message: str


class PongEventData(BaseModel):
    """Событие на команду ping"""

    timestamp: datetime = Field(default_factory=datetime.now)
