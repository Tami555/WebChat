from src.schemas.enums import AvailableMediaType


def get_file_type_for_message(file_content_type: str) -> AvailableMediaType | None:
    """Определяет тип файла для сообщения"""
    content_type = file_content_type.strip().split("/")[0]
    match content_type:
        case "audio":
            return AvailableMediaType.VOICE

        case file_type if file_type in ["image", "video"]:
            return AvailableMediaType.IMAGE

        case file_type if file_type in ["text", "application", "font"]:
            return AvailableMediaType.FILE

        case _:
            return None


def is_image_file(content_type: str) -> bool:
    """Проверяет, что файл — изображение"""
    return content_type.strip().lower().startswith("image/")


def get_content_type_by_extension(extension: str) -> str:
    """Возвращает MIME-тип по расширению файла"""
    content_types = {
        ".txt": "text/plain",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".mp4": "video/mp4",
        ".pdf": "application/pdf",
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xls": "application/vnd.ms-excel",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".zip": "application/zip",
        ".rar": "application/x-rar-compressed",
    }
    return content_types.get(extension.lower(), "application/octet-stream")
