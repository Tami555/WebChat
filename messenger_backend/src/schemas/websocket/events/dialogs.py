from pydantic import BaseModel

from src.schemas import DialogIdRequest


class DialogDeletedEventData(DialogIdRequest, BaseModel):
    """Событие удаления диалога"""

    deleted_by: str  # username
