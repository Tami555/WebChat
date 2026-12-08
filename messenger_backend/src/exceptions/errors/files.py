from fastapi import status

from ..base import BaseAppException


class NotCorrectMessageTypeForFileTypeError(BaseAppException):
    """Тип сообщения не соответствует переданному типу файла"""

    def __init__(self, message_type: str, file_type: str):
        super().__init__(
            message=f"Для типа сообщения {message_type}, не подходит тип файла {file_type}",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )


class InvalidAvatarFileError(BaseAppException):
    """Невалидный файл аватара"""

    def __init__(self, content_type: str):
        super().__init__(
            message=f"Аватар должен быть изображением, получен: {content_type}",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )


class InvalidMessageFileUrlError(BaseAppException):
    """Файл не относится к этому чату"""

    def __init__(self):
        super().__init__(
            message="Файл не относится к этому чату",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


class FilePathNotFoundError(BaseAppException):
    """Файл не найден"""

    def __init__(self):
        super().__init__(
            message="Файл не найден",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class FileSizeTooLargeError(BaseAppException):
    """Файл превышает допустимый размер"""

    def __init__(self, max_size_mb: int = 5):
        super().__init__(
            message=f"Размер файла не должен превышать {max_size_mb} МБ",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )
