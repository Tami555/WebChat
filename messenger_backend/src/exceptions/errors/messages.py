from fastapi import status

from ..base import BaseAppException


class MissedDataForMessageTypeError(BaseAppException):
    """Сообщение определенного типа не содержит необходимые атрибуты данных"""

    def __init__(self, message_type: str, data: tuple):
        super().__init__(
            message=f"Для типа сообщения {message_type}, необходимо указать данные {",".join(data)}",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class MessageNotFoundError(BaseAppException):
    """Сообщение не найдено"""

    def __init__(self):
        super().__init__(
            message="Сообщение не найдено", status_code=status.HTTP_404_NOT_FOUND
        )


class FutureTimestampMessageError(BaseAppException):
    """Дата сообщения в будущем"""

    def __init__(self):
        super().__init__(
            message="Дата сообщения не может быть в будущем",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class MessageChangeTimeExpiredError(BaseAppException):
    """Время изменения сообщения истекло"""

    def __init__(self):
        super().__init__(
            message="Время изменения сообщения истекло",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class UserIsNotMessageSenderError(BaseAppException):
    """Изменять сообщение может только отправитель"""

    def __init__(self):
        super().__init__(
            message="Изменять сообщение может только отправитель",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class MessageBecomeEmptyError(BaseAppException):
    """Сообщение не может быть пустым"""

    def __init__(self):
        super().__init__(
            message="Сообщение должно содержать текст, файл или стикер",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class SystemMessagesNotChangedError(BaseAppException):
    """Системные сообщения нельзя изменить"""

    def __init__(self):
        super().__init__(
            message="Системные сообщения нельзя изменить",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class InvalidMessageUpdateError(BaseAppException):
    """Изменения не поддерживаются для типа сообщения"""

    def __init__(self):
        super().__init__(
            message="Переданные поля нельзя изменить для этого типа сообщения",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class ContradictoryMessageUpdateError(BaseAppException):
    """Противоречивые параметры обновления сообщения"""

    def __init__(self):
        super().__init__(
            message="Нельзя одновременно передать новое значение и запросить удаление существующего",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class EmptyChangeMessageError(BaseAppException):
    """Пустое изменение сообщения"""

    def __init__(self):
        super().__init__(
            message="Данные для изменения сообщения не переданны",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class ReplyMessageCannotReferToItself(BaseAppException):
    """Ответное сообщение не может ссылаться само на себя"""

    def __init__(self):
        super().__init__(
            message="Ответное сообщение не может ссылаться само на себя",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class MessageDeleteTimeExpiredError(BaseAppException):
    """Время удаления сообщения истекло"""

    def __init__(self):
        super().__init__(
            message="Время удаления сообщения истекло",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class UserCannotDeleteMessageError(BaseAppException):
    """Удалять сообщение может только отправитель"""

    def __init__(self):
        super().__init__(
            message="Удалять сообщение может только отправитель",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class InvalidMessageContentError(BaseAppException):
    """Сообщение определенного типа содержит данные, которые для него не предусмотрены"""

    def __init__(self, message_type: str, data: tuple):
        super().__init__(
            message=f"Для типа сообщения {message_type} нельзя указывать данные {",".join(data)}",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


class SystemMessageCreationForbiddenError(BaseAppException):
    """Системные сообщения создаются только сервером"""

    def __init__(self):
        super().__init__(
            message="Системные сообщения создаются только сервером",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class FileAlreadyAttachedError(BaseAppException):
    """Файл уже прикреплен к другому сообщению"""

    def __init__(self):
        super().__init__(
            message="Файл уже прикреплен к другому сообщению",
            status_code=status.HTTP_409_CONFLICT,
        )

class UnsupportedMessageTypeError(BaseAppException):
    """Неподдерживаемый тип сообщения"""

    def __init__(self, message_type: str):
        super().__init__(
            message=f"Неподдерживаемый тип сообщения: {message_type}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
