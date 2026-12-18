__all__ = (
    "exception_handler",
    "BaseAppException",
    "InvalidTokenError",
    "TokenTypeMismatchError",
    "UserNotFoundError",
    "UserAlreadyExistsError",
    "PhoneAlreadyExistsError",
    "UsernameAlreadyExistsError",
    "VerificationCodeExpiredError",
    "InvalidVerificationCodeError",
    "TooManyAttemptsError",
    "MemberAlreadyExistsError",
    "CreatorIsNotMemberError",
    "RecurringMembersError",
    "GroupNotFoundError",
    "UserIsNotGroupMemberError",
    "UserIsNotGroupAdminError",
    "CannotModifyGroupCreatorError",
    "GroupMemberNotFoundError",
    "GroupIsPrivateError",
    "UserIsNotGroupCreatorError",
    "AlreadyGroupCreatorError",
    "EmptyGroupUpdateError",
    "InvalidGroupAvatarUrlError",
    "ContradictoryGroupUpdateError",
    "DialogAlreadyExistsError",
    "DialogWithOneUserError",
    "DialogNotFoundError",
    "UserIsNotDialogInterlocutorError",
    "NotCorrectMessageTypeForFileTypeError",
    "InvalidAvatarFileError",
    "FilePathNotFoundError",
    "FileSizeTooLargeError",
    "InvalidMessageFileUrlError",
    "MissedDataForMessageTypeError",
    "MessageNotFoundError",
    "FutureTimestampMessageError",
    "MessageChangeTimeExpiredError",
    "UserIsNotMessageSenderError",
    "MessageDeleteTimeExpiredError",
    "UserCannotDeleteMessageError",
    "InvalidMessageContentError",
    "SystemMessageCreationForbiddenError",
    "UnsupportedMessageTypeError",
    "FileAlreadyAttachedError",
    "MessageBecomeEmptyError",
    "SystemMessagesNotChangedError",
    "InvalidMessageUpdateError",
    "EmptyChangeMessageError",
    "ReplyMessageCannotReferToItself",
    "ContradictoryMessageUpdateError",
    "UnsupportedChatTypeError",
    "ConflictingMessageCursorsError",
    "StickerNotFoundError",
    "WebSocketCommandTypeNotFoundError",
)


from .handler import exception_handler
from .base import BaseAppException
from .errors.auth import InvalidTokenError, TokenTypeMismatchError
from .errors.users import (
    UserNotFoundError,
    UserAlreadyExistsError,
    PhoneAlreadyExistsError,
    UsernameAlreadyExistsError,
)
from .errors.verification import (
    VerificationCodeExpiredError,
    InvalidVerificationCodeError,
    TooManyAttemptsError,
)
from .errors.groups import (
    MemberAlreadyExistsError,
    CreatorIsNotMemberError,
    RecurringMembersError,
    GroupNotFoundError,
    UserIsNotGroupMemberError,
    UserIsNotGroupAdminError,
    CannotModifyGroupCreatorError,
    GroupMemberNotFoundError,
    GroupIsPrivateError,
    UserIsNotGroupCreatorError,
    AlreadyGroupCreatorError,
    EmptyGroupUpdateError,
    InvalidGroupAvatarUrlError,
    ContradictoryGroupUpdateError
)
from .errors.dialogs import (
    DialogAlreadyExistsError,
    DialogWithOneUserError,
    DialogNotFoundError,
    UserIsNotDialogInterlocutorError,
)
from .errors.files import (
    NotCorrectMessageTypeForFileTypeError,
    InvalidAvatarFileError,
    FilePathNotFoundError,
    FileSizeTooLargeError,
    InvalidMessageFileUrlError,
)
from .errors.messages import (
    MissedDataForMessageTypeError,
    MessageNotFoundError,
    FutureTimestampMessageError,
    MessageChangeTimeExpiredError,
    UserIsNotMessageSenderError,
    MessageBecomeEmptyError,
    SystemMessagesNotChangedError,
    InvalidMessageUpdateError,
    EmptyChangeMessageError,
    ReplyMessageCannotReferToItself,
    ContradictoryMessageUpdateError,
    MessageDeleteTimeExpiredError,
    UserCannotDeleteMessageError,
    InvalidMessageContentError,
    SystemMessageCreationForbiddenError,
    FileAlreadyAttachedError,
    UnsupportedMessageTypeError
)
from .errors.chats import UnsupportedChatTypeError, ConflictingMessageCursorsError
from .errors.stickers import StickerNotFoundError
from .errors.websocket import WebSocketCommandTypeNotFoundError
