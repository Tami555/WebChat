import pytest
from uuid import UUID, uuid4
from pathlib import Path
from datetime import datetime, timedelta

from src.core.config import get_settings
from src.crud import MessageCRUD
from src.models import Messages
from src.schemas import (
    MessageResponse,
    MessagesPageResponse,
    MessageUpdateResponse,
    DeleteMessageResponse,
)
from src.schemas.enums import ChatType, MessageType
from tests.helpers.assertions import (
    DatabaseAssertions,
    HttpAssertions,
    MessageDatabaseAssertions,
    GroupDatabaseAssertions,
    DialogDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers import url_builder
from tests.fixtures.data import MessagesDataFactory
from tests.helpers.factories import FileFactory
from tests.fixtures.messages import create_message


class TestMessages:
    """Тесты сообщений"""

    create_message_url = url_builder.messages("create", "dev")
    update_message_url = url_builder.messages("update", "dev")

    @staticmethod
    def get_messages_url(chat_id: UUID):
        return url_builder.chats(str(chat_id), "messages")

    @staticmethod
    def delete_message_url(message_id: UUID):
        return url_builder.messages(str(message_id), "dev")

    class TestCreateMessage:
        """Тесты создания сообщений"""

        class TestWithoutFile:
            """Тесты создания сообщения без файла"""

            class TestDialog:
                """Тесты для диалогов"""

                @pytest.mark.asyncio
                async def test_create_text_message_in_dialog_success(
                    self,
                    auth_client_user_1,
                    created_user_1,
                    created_dialog_user1_user2,
                    test_db,
                ):
                    """Тест: создание текстового сообщения в диалоге"""

                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS, chat_id=str(chat_id)
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()
                    MessageResponse.model_validate(result)  # ответ - созданное сообщение
                    assert "id" in result

                    # Проверяем, что сообщение создано
                    async for session in test_db.create_session():
                        message = await MessageDatabaseAssertions.assert_message_exists(
                            session=session,
                            message_id=result["id"],
                            sender_id=created_user_1.id,
                            content=data["content"],
                        )
                        await DialogDatabaseAssertions.assert_last_message(
                            session=session,
                            dialog_id=chat_id,
                            last_message_id=message.id,
                        )

                @pytest.mark.asyncio
                async def test_create_text_message_with_reply_in_dialog_success(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                    created_message_in_dialog_1_2,
                    test_db,
                ):
                    """Тест: создание сообщения с ответом на другое сообщение"""

                    chat_id = created_dialog_user1_user2.id
                    reply_to_id = created_message_in_dialog_1_2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        reply_message_id=reply_to_id,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()

                    async for session in test_db.create_session():
                        await MessageDatabaseAssertions.assert_reply_to_message(
                            session=session,
                            message_id=result["id"],
                            reply_to_id=reply_to_id,
                            content=data["content"],
                        )

                @pytest.mark.asyncio
                async def test_create_message_with_sticker_in_dialog_success(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                    created_sticker,
                    test_db,
                ):
                    """Тест: создание сообщения со стикером"""

                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        message_type=MessageType.STICKER,
                        sticker_id=str(created_sticker.id),
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()
                    async for session in test_db.create_session():
                        await MessageDatabaseAssertions.assert_sticker_message(
                            session=session,
                            message_id=result["id"],
                            sticker_id=created_sticker.id,
                        )

                @pytest.mark.asyncio
                async def test_create_message_with_sticker_and_reply_in_dialog_success(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                    created_sticker,
                    created_message_in_dialog_1_2,
                    test_db,
                ):
                    """Тест: создание сообщения со стикером и ответом"""

                    chat_id = created_dialog_user1_user2.id
                    reply_to_id = created_message_in_dialog_1_2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        message_type=MessageType.STICKER,
                        sticker_id=str(created_sticker.id),
                        reply_message_id=reply_to_id,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()

                    async for session in test_db.create_session():
                        await MessageDatabaseAssertions.assert_reply_to_message(
                            session=session,
                            message_id=result["id"],
                            reply_to_id=reply_to_id,
                            content=data["content"],
                        )
                        await MessageDatabaseAssertions.assert_sticker_message(
                            session=session,
                            message_id=result["id"],
                            sticker_id=created_sticker.id,
                        )

                @pytest.mark.asyncio
                async def test_create_message_in_dialog_not_member(
                    self,
                    auth_client_user_2,
                    created_dialog_user1_user3,
                ):
                    """Тест: создание сообщения в диалоге, где пользователь не участник"""
                    chat_id = created_dialog_user1_user3.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS, chat_id=str(chat_id)
                    )
                    response = await auth_client_user_2.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_error_response(
                        response=response,
                        expected_message="Вы не являетесь участником данного диалога",
                        expected_status=403,
                    )

            class TestGroup:
                """Тесты для групп"""

                @pytest.mark.asyncio
                async def test_create_text_message_in_group_success(
                    self,
                    auth_client_user_1,
                    created_user_1,
                    created_group_user1_user2_user3,
                    test_db,
                ):
                    """Тест: создание текстового сообщения в группе"""

                    chat_id = created_group_user1_user2_user3.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.GROUP, chat_id=str(chat_id)
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()
                    MessageResponse.model_validate(result)  # ответ - созданное сообщение
                    assert "id" in result

                    # Проверяем, что сообщение создано
                    async for session in test_db.create_session():
                        message = await MessageDatabaseAssertions.assert_message_exists(
                            session=session,
                            message_id=result["id"],
                            sender_id=created_user_1.id,
                            content=data["content"],
                        )
                        await GroupDatabaseAssertions.assert_last_message(
                            session=session,
                            group_id=chat_id,
                            last_message_id=message.id,
                        )

                @pytest.mark.asyncio
                async def test_create_text_message_with_reply_in_group_success(
                    self,
                    auth_client_user_1,
                    created_group_user1_user2_user3,
                    created_message_in_group_1_2_3,
                    test_db,
                ):
                    """Тест: создание сообщения с ответом на другое сообщение"""

                    chat_id = created_group_user1_user2_user3.id
                    reply_to_id = created_message_in_group_1_2_3.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.GROUP,
                        chat_id=str(chat_id),
                        reply_message_id=reply_to_id,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()

                    # Проверяем reply_to_id
                    async for session in test_db.create_session():
                        await MessageDatabaseAssertions.assert_reply_to_message(
                            session=session,
                            message_id=result["id"],
                            reply_to_id=reply_to_id,
                            content=data["content"],
                        )

                @pytest.mark.asyncio
                async def test_create_message_with_sticker_in_group_success(
                    self,
                    auth_client_user_1,
                    created_group_user1_user2_user3,
                    created_sticker,
                    test_db,
                ):
                    """Тест: создание сообщения со стикером"""

                    chat_id = created_group_user1_user2_user3.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.GROUP,
                        chat_id=str(chat_id),
                        message_type=MessageType.STICKER,
                        sticker_id=str(created_sticker.id),
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()
                    async for session in test_db.create_session():
                        await MessageDatabaseAssertions.assert_sticker_message(
                            session=session,
                            message_id=result["id"],
                            sticker_id=created_sticker.id,
                        )

                @pytest.mark.asyncio
                async def test_create_message_with_sticker_and_reply_in_group_success(
                    self,
                    auth_client_user_1,
                    created_group_user1_user2_user3,
                    created_sticker,
                    created_message_in_group_1_2_3,
                    test_db,
                ):
                    """Тест: создание сообщения со стикером и ответом"""

                    chat_id = created_group_user1_user2_user3.id
                    reply_to_id = created_message_in_group_1_2_3.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.GROUP,
                        chat_id=str(chat_id),
                        message_type=MessageType.STICKER,
                        sticker_id=str(created_sticker.id),
                        reply_message_id=reply_to_id,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    assert response.status_code == 200
                    result = response.json()

                    async for session in test_db.create_session():
                        await MessageDatabaseAssertions.assert_reply_to_message(
                            session=session,
                            message_id=result["id"],
                            reply_to_id=reply_to_id,
                            content=data["content"],
                        )
                        await MessageDatabaseAssertions.assert_sticker_message(
                            session=session,
                            message_id=result["id"],
                            sticker_id=created_sticker.id,
                        )

                @pytest.mark.asyncio
                async def test_create_message_in_group_not_member(
                    self,
                    auth_client_user_2,
                    created_group_user1_user3,
                ):
                    """Тест: создание сообщения в группе, где пользователь не участник"""
                    chat_id = created_group_user1_user3.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.GROUP, chat_id=str(chat_id)
                    )
                    response = await auth_client_user_2.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_error_response(
                        response=response,
                        expected_message="Вы не являетесь участником группы",
                        expected_status=403,
                    )

            class TestCommon:
                """Общие тесты для всех чатов"""

                @pytest.mark.asyncio
                async def test_create_message_unauthorized(
                    self,
                    client,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения без авторизации"""
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS, chat_id=str(chat_id)
                    )
                    response = await client.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_unauthorized_error(
                        response=response,
                        expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
                    )

                @pytest.mark.asyncio
                async def test_create_message_invalid_token(
                    self,
                    client,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения с невалидным токеном"""
                    client.headers["Authorization"] = "Bearer invalid_token"
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS, chat_id=str(chat_id)
                    )
                    response = await client.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_unauthorized_error(
                        response=response,
                        expected_message="Невалидный токен",
                    )

                @pytest.mark.asyncio
                async def test_create_message_non_existent_chat(
                    self,
                    auth_client_user_1,
                ):
                    """Тест: создание сообщения в несуществующем чате"""
                    chat_id = uuid4()
                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS, chat_id=str(chat_id)
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_not_found_error(
                        response=response,
                        expected_message="Диалог не найден",
                    )

                @pytest.mark.asyncio
                async def test_create_message_text_without_content(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание текстового сообщения без content"""
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS, chat_id=str(chat_id), content=None
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_validation_error(
                        response=response,
                        expected_message="Для типа сообщения text, необходимо указать данные content",
                    )

                @pytest.mark.asyncio
                async def test_create_message_sticker_without_sticker_id(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения со стикером без sticker_id"""
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        message_type=MessageType.STICKER,
                        sticker_id=None,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_validation_error(
                        response=response,
                        expected_message="Для типа сообщения sticker, необходимо указать данные sticker_id",
                    )

                @pytest.mark.asyncio
                async def test_create_message_file_without_file_url(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения типа file без file_url"""
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        message_type=MessageType.FILE,
                        file_url=None,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_validation_error(
                        response=response,
                        expected_message="Для типа сообщения file, необходимо указать данные file_url",
                    )

                @pytest.mark.asyncio
                async def test_create_message_with_non_existent_reply(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения с несуществующим reply_message_id"""
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        reply_message_id=str(uuid4()),
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_not_found_error(
                        response=response,
                        expected_message="Сообщение не найдено",
                    )

                @pytest.mark.asyncio
                async def test_create_message_with_non_existent_sticker(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения с несуществующим sticker_id"""
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        message_type=MessageType.STICKER,
                        sticker_id=str(uuid4()),
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_not_found_error(
                        response=response,
                        expected_message="Стикер не найден",
                    )

                @pytest.mark.asyncio
                async def test_create_message_with_future_timestamp(
                    self,
                    auth_client_user_1,
                    created_dialog_user1_user2,
                ):
                    """Тест: создание сообщения с датой в будущем"""
                    from datetime import datetime, timedelta

                    future_time = datetime.now() + timedelta(days=1)
                    chat_id = created_dialog_user1_user2.id

                    data = MessagesDataFactory.create_message_data(
                        chat_type=ChatType.DIALOGS,
                        chat_id=str(chat_id),
                        created_at=future_time,
                    )
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                    )
                    HttpAssertions.assert_error_response(
                        response=response,
                        expected_message="Дата сообщения не может быть в будущем",
                        expected_status=400,
                    )

        class TestWithFile:
            """Тесты создания сообщения с файлом"""

            base_path = Path(__file__).parent.parent.parent / "test_media"

            @pytest.mark.asyncio
            async def test_create_file_message_with_file_success(
                self,
                created_user_1,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_text_file,
                test_db,
            ):
                """Тест: создание сообщения с типом FILE и файлом text/plain"""
                chat_id = created_dialog_user1_user2.id
                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(chat_id),
                    message_type=MessageType.FILE,
                    content=None,
                )

                with open(test_text_file, "rb") as f:
                    files = {"message_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                        files=files,
                    )
                assert response.status_code == 200
                result = response.json()

                async for session in test_db.create_session():
                    message = await MessageDatabaseAssertions.assert_message_exists(
                        session=session,
                        message_id=result["id"],
                        sender_id=created_user_1.id,
                    )
                    assert message.type == MessageType.FILE
                    assert message.file_url is not None

                    # Проверяем, что файл сохранен и удаляем его
                    FilesAssertions.assert_file_exists_and_delete(
                        file_path=str(message.file_url), chat_id=chat_id
                    )

            @pytest.mark.asyncio
            async def test_create_image_message_with_file_success(
                self,
                created_user_1,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_image_file,
                test_db,
            ):
                """Тест: создание сообщения с типом IMAGE и файлом image/jpg"""

                chat_id = created_dialog_user1_user2.id

                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(chat_id),
                    message_type=MessageType.IMAGE,
                    content=None,
                )
                with open(test_image_file, "rb") as f:
                    files = {"message_file": ("test.jpg", f, "image/jpeg")}
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                        files=files,
                    )
                assert response.status_code == 200
                result = response.json()

                async for session in test_db.create_session():
                    message = await MessageDatabaseAssertions.assert_message_exists(
                        session=session,
                        message_id=result["id"],
                        sender_id=created_user_1.id,
                    )
                    assert message.type == MessageType.IMAGE
                    assert message.file_url is not None

                    # Проверяем, что файл сохранен и удаляем его
                    FilesAssertions.assert_file_exists_and_delete(
                        file_path=str(message.file_url), chat_id=chat_id
                    )

            @pytest.mark.asyncio
            async def test_create_voice_message_with_file_success(
                self,
                created_user_1,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_audio_file,
                test_db,
            ):
                """Тест: создание сообщения с типом VOICE и файлом audio/mpeg"""

                chat_id = created_dialog_user1_user2.id
                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(chat_id),
                    message_type=MessageType.VOICE,
                    content=None,
                )

                with open(test_audio_file, "rb") as f:
                    files = {"message_file": ("test.mp3", f, "audio/mpeg")}
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_success_response(response, dict, 200)
                result = response.json()

                async for session in test_db.create_session():
                    message = await MessageDatabaseAssertions.assert_message_exists(
                        session=session,
                        message_id=result["id"],
                        sender_id=created_user_1.id,
                    )
                    assert message.type == MessageType.VOICE
                    assert message.file_url is not None

                    # Проверяем, что файл сохранен и удаляем его
                    FilesAssertions.assert_file_exists_and_delete(
                        file_path=str(message.file_url), chat_id=chat_id
                    )

            @pytest.mark.asyncio
            async def test_create_text_message_with_file_wrong_type(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_text_file,
            ):
                """Тест: создание сообщения с типом TEXT, но с файлом"""
                chat_id = created_dialog_user1_user2.id

                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(chat_id),
                )
                with open(test_text_file, "rb") as f:
                    files = {"message_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                        files=files,
                    )
                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Для типа сообщения text, не подходит тип файла text/plain",
                    expected_status=415,
                )

            @pytest.mark.asyncio
            async def test_create_image_message_with_file_wrong_type(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_text_file,
            ):
                """Тест: создание сообщения с типом IMAGE, но с txt файлом"""
                chat_id = created_dialog_user1_user2.id

                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(chat_id),
                    message_type=MessageType.IMAGE,
                )

                with open(test_text_file, "rb") as f:
                    files = {"message_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Для типа сообщения image, не подходит тип файла text/plain",
                    expected_status=415,
                )

            @pytest.mark.asyncio
            async def test_create_message_file_without_file_url(
                self,
                test_text_file,
                created_user_1,
                auth_client_user_1,
                created_dialog_user1_user2,
            ):
                """Тест: создание сообщения с типом file без file_url
                Ожидается успех, т.к file_url добавиться автоматически
                """
                chat_id = created_dialog_user1_user2.id

                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(chat_id),
                    message_type=MessageType.FILE,
                    file_url=None,
                )
                with open(test_text_file, "rb") as f:
                    files = {"message_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestMessages.create_message_url,
                        data=data,
                        files=files,
                    )
                assert response.status_code == 200
                # Удаляем
                FileFactory.cleanup_test_messages_files(chat_id)

    class TestUpdateMessage:
        """Тесты редактирования сообщений через HTTP"""

        @pytest.mark.asyncio
        async def test_update_text_content_success(
            self,
            auth_client_user_1,
            created_message_in_dialog_1_2,
            test_db,
        ):
            """Тест: редактирование текста сообщения (успешно)"""
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                content="Edited message content",
            )

            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_success_response(
                response,
                dict,
                200,
            )
            result = MessageUpdateResponse.model_validate(response.json())
            assert result.id == created_message_in_dialog_1_2.id
            assert result.chat_id == created_message_in_dialog_1_2.dialog_id
            assert result.changes == {"content": "Edited message content"}

            async for session in test_db.create_session():
                message = await MessageDatabaseAssertions.assert_message_exists(
                    session=session,
                    message_id=created_message_in_dialog_1_2.id,
                    sender_id=created_message_in_dialog_1_2.sender_id,
                    content="Edited message content",
                )
                assert message.is_edited is True
                assert message.edited_at is not None

        @pytest.mark.asyncio
        async def test_add_reply_message_success(
            self,
            auth_client_user_1,
            created_message_in_dialog_1_2,
            test_db,
        ):
            """Тест: добавление ответного сообщения (успешно)"""
            async for session in test_db.create_session():
                from src.models import Messages
                from src.crud import MessageCRUD

                reply_message = Messages(
                    sender_id=created_message_in_dialog_1_2.sender_id,
                    dialog_id=created_message_in_dialog_1_2.dialog_id,
                    type=MessageType.TEXT,
                    content="Reply target",
                )
                reply_message = await MessageCRUD.create_message(reply_message, session)

            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                reply_message_id=str(reply_message.id),
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            assert response.status_code == 200
            assert response.json()["changes"]["reply_message_id"] == str(reply_message.id)

            async for session in test_db.create_session():
                await MessageDatabaseAssertions.assert_reply_to_message(
                    session=session,
                    message_id=created_message_in_dialog_1_2.id,
                    reply_to_id=reply_message.id,
                    content=created_message_in_dialog_1_2.content,
                )

        @pytest.mark.asyncio
        async def test_delete_reply_message_success(
            self,
            auth_client_user_1,
            created_message_with_reply_message_in_dialog_1_2,
            test_db,
        ):
            """Тест: удаление ответного сообщения (успешно)"""

            data = MessagesDataFactory.update_message_data(
                created_message_with_reply_message_in_dialog_1_2.id,
                reply_message_delete=True,
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )
            assert response.status_code == 200
            assert response.json()["changes"] == {"reply_message_id": None}

            async for session in test_db.create_session():
                message = await MessageDatabaseAssertions.assert_message_exists(
                    session=session,
                    message_id=created_message_with_reply_message_in_dialog_1_2.id,
                    sender_id=created_message_with_reply_message_in_dialog_1_2.sender_id,
                    content=created_message_with_reply_message_in_dialog_1_2.content,
                )
                assert message.reply_to_id is None

        @pytest.mark.asyncio
        async def test_update_text_message_to_file_success(
            self,
            auth_client_user_1,
            created_message_in_dialog_1_2,
            test_db,
        ):
            """Тест: преобразование текстового сообщения в файловое (успешно)"""
            # файл должен лежать в папке этого же чата
            file_url = f"user_files/chats/{created_message_in_dialog_1_2.dialog_id}/file/test.txt"
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                file_url=file_url,
            )

            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            assert response.status_code == 200
            assert response.json()["changes"] == {"file_url": file_url, "type": "file"}

            async for session in test_db.create_session():
                message = await MessageDatabaseAssertions.assert_message_exists(
                    session=session,
                    message_id=created_message_in_dialog_1_2.id,
                    sender_id=created_message_in_dialog_1_2.sender_id,
                    content=created_message_in_dialog_1_2.content,
                )
                assert message.type == MessageType.FILE
                assert message.file_url == file_url

        @pytest.mark.asyncio
        async def test_update_file_message_with_multipart_success(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_text_file,
            test_db,
        ):
            """Тест: замена файла файлового сообщения через multipart-запрос (успешно)"""
            chat_id = created_dialog_user1_user2.id
            create_data = MessagesDataFactory.create_message_data(
                chat_type=ChatType.DIALOGS,
                chat_id=str(chat_id),
                message_type=MessageType.FILE,
                content="File caption",
            )
            with open(test_text_file, "rb") as file:
                create_response = await auth_client_user_1.post(
                    TestMessages.create_message_url,
                    data=create_data,
                    files={"message_file": ("test.txt", file, "text/plain")},
                )
            assert create_response.status_code == 200
            message_id = create_response.json()["id"]

            async for session in test_db.create_session():
                old_message = await MessageDatabaseAssertions.assert_message_exists(
                    session=session,
                    message_id=UUID(message_id),
                    sender_id=created_user_1.id,
                    content="File caption",
                )
                old_file_url = old_message.file_url

            update_data = MessagesDataFactory.update_message_data(UUID(message_id))
            with open(test_text_file, "rb") as file:
                update_response = await auth_client_user_1.put(
                    TestMessages.update_message_url,
                    data=update_data,
                    files={"message_file": ("replacement.txt", file, "text/plain")},
                )

            assert update_response.status_code == 200
            result = update_response.json()["changes"]
            assert "file_url" in result

            async for session in test_db.create_session():
                message = await MessageDatabaseAssertions.assert_message_exists(
                    session=session,
                    message_id=UUID(message_id),
                    sender_id=created_user_1.id,
                    content="File caption",
                )
                assert message.type == MessageType.FILE
                assert message.file_url == result["file_url"]
                assert message.file_url != old_file_url

            FilesAssertions.assert_file_not_exists(old_file_url)
            FileFactory.cleanup_test_messages_files(chat_id)

        @pytest.mark.asyncio
        async def test_delete_file_message_to_text_success(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: удаление файла и преобразование сообщения в текстовое (успешно)"""
            async for session in test_db.create_session():
                from src.models import Messages
                from src.crud import MessageCRUD

                message = Messages(
                    sender_id=created_user_1.id,
                    dialog_id=created_dialog_user1_user2.id,
                    type=MessageType.FILE,
                    content="Keep this text",
                    file_url="user_files/chats/old/file/test.txt",
                )
                message = await MessageCRUD.create_message(message, session)

            data = MessagesDataFactory.update_message_data(
                message.id,
                file_delete="true",
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            assert response.status_code == 200
            assert response.json()["changes"] == {"file_url": None, "type": "text"}

            async for session in test_db.create_session():
                updated = await MessageDatabaseAssertions.assert_message_exists(
                    session=session,
                    message_id=message.id,
                    sender_id=created_user_1.id,
                    content="Keep this text",
                )
                assert updated.type == MessageType.TEXT
                assert updated.file_url is None

        @pytest.mark.asyncio
        async def test_update_sticker_success(
            self,
            auth_client_user_1,
            created_user_1,
            created_sticker,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: редактирование стикера сообщения (успешно)"""
            async for session in test_db.create_session():
                from src.models import Messages
                from src.crud import MessageCRUD
                from src.crud import StickerCRUD
                from src.schemas import CreateStickerRequest

                sticker = await StickerCRUD.create_sticker(
                    CreateStickerRequest(
                        name="New sticker",
                        emoji="🎉",
                        file_url="/test/new-sticker.png",
                        pack_id=created_sticker.pack_id,
                    ),
                    session,
                )
                message = Messages(
                    sender_id=created_user_1.id,
                    dialog_id=created_dialog_user1_user2.id,
                    type=MessageType.STICKER,
                    sticker_id=created_sticker.id,
                    content=None,
                )
                message = await MessageCRUD.create_message(message, session)

            data = MessagesDataFactory.update_message_data(
                message.id,
                sticker_id=str(sticker.id),
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            assert response.status_code == 200
            assert response.json()["changes"] == {"sticker_id": str(sticker.id)}

            async for session in test_db.create_session():
                await MessageDatabaseAssertions.assert_sticker_message(
                    session=session,
                    message_id=message.id,
                    sticker_id=sticker.id,
                )

        @pytest.mark.asyncio
        async def test_update_message_not_sender(
            self,
            auth_client_user_2,
            created_message_in_dialog_1_2,
        ):
            """Тест: редактирование чужого сообщения (ошибка)"""
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                content="Unauthorized edit",
            )

            response = await auth_client_user_2.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Изменять сообщение может только отправитель",
                expected_status=403,
            )

        @pytest.mark.asyncio
        async def test_update_message_editing_time_expired(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: редактирование сообщения после истечения срока (ошибка)"""
            async for session in test_db.create_session():
                from src.models import Messages
                from src.crud import MessageCRUD

                message = Messages(
                    sender_id=created_user_1.id,
                    dialog_id=created_dialog_user1_user2.id,
                    type=MessageType.TEXT,
                    content="Old message",
                    created_at=datetime.now() - timedelta(days=4),
                )
                message = await MessageCRUD.create_message(message, session)

            data = MessagesDataFactory.update_message_data(
                message.id,
                content="Too late",
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Время изменения сообщения истекло",
                expected_status=400,
            )

        @pytest.mark.asyncio
        async def test_update_message_becomes_empty(
            self,
            auth_client_user_1,
            created_message_in_dialog_1_2,
        ):
            """Тест: удаление единственного текстового содержимого (ошибка)"""
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                content_delete="true",
            )

            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Сообщение должно содержать текст, файл или стикер",
                expected_status=422,
            )

        @pytest.mark.asyncio
        async def test_delete_file_without_content(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: удаление файла из сообщения без текстового содержимого (ошибка)"""
            async for session in test_db.create_session():
                from src.models import Messages
                from src.crud import MessageCRUD

                message = Messages(
                    sender_id=created_user_1.id,
                    dialog_id=created_dialog_user1_user2.id,
                    type=MessageType.FILE,
                    content=None,
                    file_url="user_files/chats/file/test.txt",
                )
                message = await MessageCRUD.create_message(message, session)

            data = MessagesDataFactory.update_message_data(
                message.id,
                file_delete="true",
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Сообщение должно содержать текст, файл или стикер",
                expected_status=422,
            )

        @pytest.mark.asyncio
        async def test_update_system_message_forbidden(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: редактирование системного сообщения (ошибка)"""
            async for session in test_db.create_session():
                from src.models import Messages
                from src.crud import MessageCRUD

                message = Messages(
                    sender_id=None,
                    dialog_id=created_dialog_user1_user2.id,
                    type=MessageType.SYSTEM,
                    content="System message",
                )
                message = await MessageCRUD.create_message(message, session)

            data = MessagesDataFactory.update_message_data(
                message.id,
                content="Changed system message",
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Системные сообщения нельзя изменить",
                expected_status=400,
            )

        @pytest.mark.asyncio
        async def test_update_nonexistent_message(
            self,
            auth_client_user_1,
        ):
            """Тест: редактирование несуществующего сообщения (ошибка)"""
            data = MessagesDataFactory.update_message_data(
                uuid4(),
                content="Missing",
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Сообщение не найдено",
                expected_status=404,
            )

        @pytest.mark.asyncio
        async def test_update_nonexistent_reply(
            self,
            auth_client_user_1,
            created_message_in_dialog_1_2,
        ):
            """Тест: установка несуществующего ответного сообщения (ошибка)"""
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                reply_message_id=str(uuid4()),
            )
            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Сообщение не найдено",
                expected_status=404,
            )

        @pytest.mark.asyncio
        async def test_update_unauthorized(
            self,
            client,
            created_message_in_dialog_1_2,
        ):
            """Тест: редактирование сообщения без авторизации"""
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                content="Unauthorized",
            )
            response = await client.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
            )

    class TestMessageFileOwnership:
        """file_url в сообщении должен указывать на файл из папки этого же чата"""

        @pytest.mark.asyncio
        async def test_create_message_with_file_of_another_chat_fail(
            self, auth_client_user_1, created_dialog_user1_user2
        ):
            """Тест: нельзя создать сообщение с файлом из другого чата"""
            data = MessagesDataFactory.create_message_data(
                chat_type=ChatType.DIALOGS,
                chat_id=str(created_dialog_user1_user2.id),
                message_type=MessageType.FILE,
                file_url=f"user_files/chats/{uuid4()}/file/foreign.txt",
            )

            response = await auth_client_user_1.post(
                TestMessages.create_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response, "Файл не относится к этому чату", 400
            )

        @pytest.mark.asyncio
        @pytest.mark.parametrize(
            "file_url",
            ["/etc/passwd", "user_files/chats/../../.env"],
        )
        async def test_create_message_with_unsafe_file_url_fail(
            self, auth_client_user_1, created_dialog_user1_user2, file_url
        ):
            """Тест: абсолютные пути и '..' в file_url отклоняются"""
            data = MessagesDataFactory.create_message_data(
                chat_type=ChatType.DIALOGS,
                chat_id=str(created_dialog_user1_user2.id),
                message_type=MessageType.FILE,
                file_url=file_url,
            )

            response = await auth_client_user_1.post(
                TestMessages.create_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response, "Файл не относится к этому чату", 400
            )

        @pytest.mark.asyncio
        async def test_update_message_with_file_of_another_chat_fail(
            self, auth_client_user_1, created_message_in_dialog_1_2
        ):
            """Тест: нельзя заменить файл сообщения файлом из другого чата"""
            data = MessagesDataFactory.update_message_data(
                created_message_in_dialog_1_2.id,
                file_url=f"user_files/chats/{uuid4()}/file/foreign.txt",
            )

            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=data,
            )

            HttpAssertions.assert_error_response(
                response, "Файл не относится к этому чату", 400
            )

    class TestDeleteMessage:
        """Тесты удаления сообщения (эндпоинт для разработчиков)"""

        class TestSuccess:
            """Успешное удаление"""

            @pytest.mark.asyncio
            async def test_delete_message_in_dialog(
                self,
                auth_client_user_1,
                created_message_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: отправитель удаляет свое сообщение в диалоге"""
                message = created_message_in_dialog_1_2

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteMessageResponse
                )
                assert result.message_id == message.id
                assert result.chat_id == created_dialog_user1_user2.id
                assert result.chat_type == ChatType.DIALOGS
                assert abs(datetime.now() - result.deleted_at) < timedelta(seconds=30)
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_not_exists(
                        session, message.id
                    )

            @pytest.mark.asyncio
            async def test_delete_message_in_group(
                self,
                auth_client_user_1,
                created_message_in_group_1_2_3,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: отправитель удаляет свое сообщение в группе"""
                message = created_message_in_group_1_2_3

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteMessageResponse
                )
                assert result.chat_id == created_group_user1_user2_user3.id
                assert result.chat_type == ChatType.GROUP
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_not_exists(
                        session, message.id
                    )

            @pytest.mark.asyncio
            async def test_group_admin_cannot_delete_foreign_message(
                self, auth_client_user_2, created_message_in_group_1_2_3
            ):
                """Тест: даже админ группы не может удалить чужое сообщение"""
                response = await auth_client_user_2.delete(
                    TestMessages.delete_message_url(created_message_in_group_1_2_3.id)
                )

                HttpAssertions.assert_error_response(
                    response, "Удалять сообщение может только отправитель", 403
                )

            @pytest.mark.asyncio
            async def test_delete_only_the_given_message(
                self,
                auth_client_user_1,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: удаляется только указанное сообщение, остальные остаются"""
                first, second, third = created_multiple_messages_in_dialog_1_2

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(second.id)
                )

                HttpAssertions.assert_success_response(response, DeleteMessageResponse)
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_not_exists(
                        session, second.id
                    )
                    await MessageDatabaseAssertions.assert_messages_count(
                        session, 2, dialog_id=created_dialog_user1_user2.id
                    )

            @pytest.mark.asyncio
            async def test_deleted_message_is_not_in_chat_messages(
                self,
                auth_client_user_1,
                auth_client_user_2,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """Тест: после удаления сообщение не возвращается в истории чата"""
                first, second, third = created_multiple_messages_in_dialog_1_2

                await auth_client_user_1.delete(TestMessages.delete_message_url(second.id))

                response = await auth_client_user_2.get(
                    TestMessages.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )
                page = HttpAssertions.assert_success_response(
                    response, MessagesPageResponse
                )
                assert {m.id for m in page.items} == {first.id, third.id}

            @pytest.mark.asyncio
            async def test_delete_message_twice(
                self, auth_client_user_1, created_message_in_dialog_1_2
            ):
                """Тест: повторное удаление того же сообщения -> 404"""
                url = TestMessages.delete_message_url(created_message_in_dialog_1_2.id)
                await auth_client_user_1.delete(url)

                response = await auth_client_user_1.delete(url)

                HttpAssertions.assert_not_found_error(response, "Сообщение не найдено")

        class TestRelatedData:
            """Что происходит со связанными данными при удалении"""

            @pytest.mark.asyncio
            async def test_statuses_are_deleted(
                self,
                auth_client_user_1,
                created_not_read_message_statuses_in_dialog_1_2,
                test_db,
            ):
                """Тест: статусы чтения удалённого сообщения удаляются вместе с ним"""
                message = created_not_read_message_statuses_in_dialog_1_2

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                HttpAssertions.assert_success_response(response, DeleteMessageResponse)
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_no_message_statuses(
                        session, message.id
                    )

            @pytest.mark.asyncio
            async def test_file_is_deleted(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: файл удалённого сообщения удаляется из хранилища"""
                chat_id = created_dialog_user1_user2.id
                file_url = FileFactory.create_stored_file(
                    f"user_files/chats/{chat_id}/file/uuid_report.txt"
                )
                message = await create_message(
                    test_db,
                    created_user_1,
                    dialog=created_dialog_user1_user2,
                    content=None,
                    message_type=MessageType.FILE,
                    file_url=file_url,
                )
                FilesAssertions.assert_file_exists(file_url)

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                HttpAssertions.assert_success_response(response, DeleteMessageResponse)
                FilesAssertions.assert_file_not_exists(file_url)
                FileFactory.cleanup_test_messages_files(created_dialog_user1_user2.id)

            @pytest.mark.asyncio
            async def test_other_files_of_chat_are_kept(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: файлы других сообщений чата не затрагиваются"""
                chat_id = created_dialog_user1_user2.id
                urls = [
                    FileFactory.create_stored_file(
                        f"user_files/chats/{chat_id}/file/uuid_{name}.txt"
                    )
                    for name in ("first", "second")
                ]
                messages = [
                    await create_message(
                        test_db,
                        created_user_1,
                        dialog=created_dialog_user1_user2,
                        content=None,
                        message_type=MessageType.FILE,
                        file_url=url,
                    )
                    for url in urls
                ]

                await auth_client_user_1.delete(
                    TestMessages.delete_message_url(messages[0].id)
                )

                FilesAssertions.assert_file_not_exists(urls[0])
                FilesAssertions.assert_file_exists_and_delete(urls[1], created_dialog_user1_user2.id)

            @pytest.mark.asyncio
            async def test_missing_file_does_not_break_deletion(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: если файла уже нет в хранилище, сообщение всё равно удаляется"""
                message = await create_message(
                    test_db,
                    created_user_1,
                    dialog=created_dialog_user1_user2,
                    content=None,
                    message_type=MessageType.FILE,
                    file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/missing.txt",
                )

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                HttpAssertions.assert_success_response(response, DeleteMessageResponse)
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_not_exists(
                        session, message.id
                    )

            @pytest.mark.asyncio
            async def test_reply_to_deleted_message_is_cleared(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                created_message_in_dialog_1_2,
                test_db,
            ):
                """Тест: сообщение-ответ остаётся, но ссылка на удалённое сообщение обнуляется"""
                answer = await create_message(
                    test_db,
                    created_user_1,
                    dialog=created_dialog_user1_user2,
                    content="Answer",
                    reply_to_id=created_message_in_dialog_1_2.id,
                )

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(created_message_in_dialog_1_2.id)
                )

                HttpAssertions.assert_success_response(response, DeleteMessageResponse)
                async for session in test_db.create_session():
                    saved = await DatabaseAssertions.assert_exists(
                        session, Messages, id=answer.id
                    )
                    assert saved.reply_to_id is None

        class TestLastMessage:
            """Последнее сообщение чата после удаления"""

            @staticmethod
            async def create_two_messages(test_db, sender, **chat):
                """Два сообщения: первое старее, второе новее (оно и последнее в чате)"""
                now = datetime.now()
                first = await create_message(
                    test_db, sender, content="first", created_at=now - timedelta(hours=2), **chat
                )
                second = await create_message(
                    test_db, sender, content="second", created_at=now - timedelta(hours=1), **chat
                )
                return first, second

            @pytest.mark.asyncio
            async def test_dialog_last_message_becomes_previous(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: удалили последнее сообщение диалога -> последним становится предыдущее"""
                first, second = await self.create_two_messages(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                await auth_client_user_1.delete(TestMessages.delete_message_url(second.id))

                async for session in test_db.create_session():
                    await DialogDatabaseAssertions.assert_last_message(
                        session, created_dialog_user1_user2.id, first.id
                    )

            @pytest.mark.asyncio
            async def test_dialog_last_message_is_kept_when_deleting_other(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: удалили не последнее сообщение -> последнее остаётся прежним"""
                first, second = await self.create_two_messages(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                await auth_client_user_1.delete(TestMessages.delete_message_url(first.id))

                async for session in test_db.create_session():
                    await DialogDatabaseAssertions.assert_last_message(
                        session, created_dialog_user1_user2.id, second.id
                    )

            @pytest.mark.asyncio
            async def test_dialog_without_messages_has_no_last_message(
                self,
                auth_client_user_1,
                created_message_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: удалили единственное сообщение -> у диалога нет последнего сообщения"""
                await auth_client_user_1.delete(
                    TestMessages.delete_message_url(created_message_in_dialog_1_2.id)
                )

                async for session in test_db.create_session():
                    await DialogDatabaseAssertions.assert_no_last_message(
                        session, created_dialog_user1_user2.id
                    )

            @pytest.mark.asyncio
            async def test_group_last_message_becomes_previous(
                self,
                auth_client_user_1,
                created_user_1,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: удалили последнее сообщение группы -> последним становится предыдущее"""
                first, second = await self.create_two_messages(
                    test_db, created_user_1, group=created_group_user1_user2_user3
                )

                await auth_client_user_1.delete(TestMessages.delete_message_url(second.id))

                async for session in test_db.create_session():
                    await GroupDatabaseAssertions.assert_last_message(
                        session, created_group_user1_user2_user3.id, first.id
                    )

            @pytest.mark.asyncio
            async def test_group_without_messages_has_no_last_message(
                self,
                auth_client_user_1,
                created_message_in_group_1_2_3,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: удалили единственное сообщение -> у группы нет последнего сообщения"""
                await auth_client_user_1.delete(
                    TestMessages.delete_message_url(created_message_in_group_1_2_3.id)
                )

                async for session in test_db.create_session():
                    await GroupDatabaseAssertions.assert_no_last_message(
                        session, created_group_user1_user2_user3.id
                    )

        class TestTimeLimit:
            """Ограничение по времени удаления (deletion_time)"""

            @pytest.mark.asyncio
            async def test_delete_expired_message_fail(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: время на удаление истекло -> 400, сообщение остаётся"""
                old = datetime.now() - get_settings().message.deletion_time - timedelta(minutes=1)
                message = await create_message(
                    test_db, created_user_1, dialog=created_dialog_user1_user2, created_at=old
                )

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                HttpAssertions.assert_error_response(
                    response, "Время удаления сообщения истекло", 400
                )
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_exists(
                        session, message.id, created_user_1.id, message.content
                    )

            @pytest.mark.asyncio
            async def test_delete_message_just_before_limit(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: до истечения времени (за минуту до) сообщение ещё можно удалить"""
                almost = datetime.now() - get_settings().message.deletion_time + timedelta(minutes=1)
                message = await create_message(
                    test_db, created_user_1, dialog=created_dialog_user1_user2, created_at=almost
                )

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(message.id)
                )

                HttpAssertions.assert_success_response(response, DeleteMessageResponse)

        class TestErrors:
            """Ошибки удаления"""

            @pytest.mark.asyncio
            async def test_delete_foreign_message_fail(
                self, auth_client_user_2, created_message_in_dialog_1_2, test_db
            ):
                """Тест: удалить чужое сообщение нельзя -> 403, сообщение остаётся"""
                message = created_message_in_dialog_1_2

                response = await auth_client_user_2.delete(
                    TestMessages.delete_message_url(message.id)
                )

                HttpAssertions.assert_error_response(
                    response, "Удалять сообщение может только отправитель", 403
                )
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_exists(
                        session, message.id, message.sender_id, message.content
                    )

            @pytest.mark.asyncio
            async def test_delete_system_message_fail(
                self, auth_client_user_1, created_group_user1_user2_user3, test_db
            ):
                """Тест: системное сообщение (у него нет отправителя) удалить нельзя -> 403"""
                async with test_db.session_factory() as session:
                    system = await MessageCRUD.create_message(
                        Messages(
                            type=MessageType.SYSTEM,
                            group_id=created_group_user1_user2_user3.id,
                            content="user добавлен(а) в группу",
                            created_at=datetime.now(),
                        ),
                        session,
                    )

                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(system.id)
                )

                HttpAssertions.assert_error_response(
                    response, "Удалять сообщение может только отправитель", 403
                )

            @pytest.mark.asyncio
            async def test_delete_message_not_found(self, auth_client_user_1):
                """Тест: несуществующее сообщение -> 404"""
                response = await auth_client_user_1.delete(
                    TestMessages.delete_message_url(uuid4())
                )

                HttpAssertions.assert_not_found_error(response, "Сообщение не найдено")

            @pytest.mark.asyncio
            async def test_delete_message_invalid_id(self, auth_client_user_1):
                """Тест: id сообщения не UUID -> 422"""
                response = await auth_client_user_1.delete(
                    url_builder.messages("not-a-uuid", "dev")
                )

                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_delete_message_unauthorized(
                self, client, created_message_in_dialog_1_2
            ):
                """Тест: без авторизации -> 401"""
                response = await client.delete(
                    TestMessages.delete_message_url(created_message_in_dialog_1_2.id)
                )

                HttpAssertions.assert_unauthorized_error(
                    response, "Вы не авторизованы! Войдите пожалуйста в аккаунт"
                )

    class TestMessageContentRules:
        """Тип сообщения должен соответствовать переданному содержимому"""

        @staticmethod
        def build(chat, **kwargs) -> dict:
            """Данные для создания сообщения в диалоге"""
            return MessagesDataFactory.create_message_data(
                chat_type=ChatType.DIALOGS, chat_id=str(chat.id), **kwargs
            )

        @staticmethod
        async def create(client, data):
            return await client.post(TestMessages.create_message_url, data=data)

        @pytest.mark.asyncio
        async def test_sticker_message_success(
            self, auth_client_user_1, created_dialog_user1_user2, created_sticker
        ):
            """Тест: стикер только со sticker_id (без текста и файла) создаётся"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=MessageType.STICKER,
                sticker_id=str(created_sticker.id),
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_success_response(response, MessageResponse)

        @pytest.mark.asyncio
        async def test_sticker_with_content_fail(
            self, auth_client_user_1, created_dialog_user1_user2, created_sticker
        ):
            """Тест: у стикера не может быть текста -> 422"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=MessageType.STICKER,
                sticker_id=str(created_sticker.id),
                content="Привет",
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                "Для типа сообщения sticker нельзя указывать данные content",
                422,
            )

        @pytest.mark.asyncio
        async def test_sticker_with_file_url_fail(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            created_sticker,
        ):
            """Тест: у стикера не может быть файла -> 422"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=MessageType.STICKER,
                sticker_id=str(created_sticker.id),
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.txt",
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                "Для типа сообщения sticker нельзя указывать данные file_url",
                422,
            )

        @pytest.mark.asyncio
        async def test_sticker_with_content_and_file_url_lists_both(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            created_sticker,
        ):
            """Тест: стикер с текстом и файлом -> в ошибке перечислены оба лишних поля"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=MessageType.STICKER,
                sticker_id=str(created_sticker.id),
                content="Привет",
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.txt",
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                "Для типа сообщения sticker нельзя указывать данные content,file_url",
                422,
            )

        @pytest.mark.asyncio
        async def test_text_with_sticker_fail(
            self, auth_client_user_1, created_dialog_user1_user2, created_sticker
        ):
            """Тест: у текстового сообщения не может быть sticker_id -> 422"""
            data = self.build(
                created_dialog_user1_user2, sticker_id=str(created_sticker.id)
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                "Для типа сообщения text нельзя указывать данные sticker_id",
                422,
            )

        @pytest.mark.asyncio
        async def test_text_with_unknown_sticker_is_not_a_server_error(
            self, auth_client_user_1, created_dialog_user1_user2, test_db
        ):
            """Тест: текст с несуществующим sticker_id -> 422, сообщение не создаётся"""
            data = self.build(created_dialog_user1_user2, sticker_id=str(uuid4()))

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                "Для типа сообщения text нельзя указывать данные sticker_id",
                422,
            )
            async for session in test_db.create_session():
                await MessageDatabaseAssertions.assert_messages_count(
                    session, 0, dialog_id=created_dialog_user1_user2.id
                )

        @pytest.mark.asyncio
        async def test_text_with_file_url_fail(
            self, auth_client_user_1, created_dialog_user1_user2
        ):
            """Тест: у текстового сообщения не может быть файла -> 422"""
            data = self.build(
                created_dialog_user1_user2,
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.txt",
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                "Для типа сообщения text нельзя указывать данные file_url",
                422,
            )

        @pytest.mark.asyncio
        @pytest.mark.parametrize(
            "message_type", [MessageType.IMAGE, MessageType.VOICE, MessageType.FILE]
        )
        async def test_media_with_sticker_fail(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            created_sticker,
            message_type,
        ):
            """Тест: у сообщения с файлом (image, voice, file) не может быть sticker_id -> 422"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=message_type,
                file_url=f"user_files/chats/{created_dialog_user1_user2.id}/file/uuid_a.bin",
                sticker_id=str(created_sticker.id),
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response,
                f"Для типа сообщения {message_type} нельзя указывать данные sticker_id",
                422,
            )

        @pytest.mark.asyncio
        @pytest.mark.parametrize(
            "message_type, extension",
            [
                (MessageType.IMAGE, "png"),
                (MessageType.VOICE, "mp3"),
                (MessageType.FILE, "txt"),
            ],
        )
        async def test_media_with_content_success(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            message_type,
            extension,
        ):
            """Тест: сообщение с файлом может содержать подпись (content)"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=message_type,
                content="Подпись",
                file_url=(
                    f"user_files/chats/{created_dialog_user1_user2.id}/{message_type}/uuid_a.{extension}"
                ),
            )
            response = await self.create(auth_client_user_1, data)
            result = HttpAssertions.assert_success_response(response, MessageResponse)
            assert result.content == "Подпись"
            assert result.type == message_type

        @pytest.mark.asyncio
        @pytest.mark.parametrize(
            "message_type, wrong_extension, expected_mime",
            [
                (MessageType.IMAGE, "txt", "file"),
                (MessageType.VOICE, "txt", "file"),
                (MessageType.FILE,  "png", "image"),
            ],
        )
        async def test_media_with_mismatched_file_type(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            message_type,
            wrong_extension,
            expected_mime,
        ):
            """Тест: тип сообщения не соответствует типу переданного файла → 415"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=message_type,
                content="Подпись",
                file_url=(
                    f"user_files/chats/{created_dialog_user1_user2.id}/{message_type}/uuid_a.{wrong_extension}"
                ),
            )
            response = await self.create(auth_client_user_1, data)
            HttpAssertions.assert_error_response(
                response=response,
                expected_message=f"Для типа сообщения {message_type}, не подходит тип файла {expected_mime}",
                expected_status=415,
            )

        @pytest.mark.asyncio
        async def test_system_message_cannot_be_created_by_user(
            self, auth_client_user_1, created_dialog_user1_user2, test_db
        ):
            """Тест: системное сообщение пользователь создать не может -> 403 (раньше был 500)"""
            data = self.build(
                created_dialog_user1_user2,
                message_type=MessageType.SYSTEM,
                content="Фальшивое системное сообщение",
            )

            response = await self.create(auth_client_user_1, data)

            HttpAssertions.assert_error_response(
                response, "Системные сообщения создаются только сервером", 403
            )
            async for session in test_db.create_session():
                await MessageDatabaseAssertions.assert_messages_count(
                    session, 0, dialog_id=created_dialog_user1_user2.id
                )

    class TestMessageFileUniqueness:
        """Один файл нельзя прикрепить к нескольким сообщениям"""

        @staticmethod
        def file_data(chat, file_url: str) -> dict:
            return MessagesDataFactory.create_message_data(
                chat_type=ChatType.DIALOGS,
                chat_id=str(chat.id),
                message_type=MessageType.FILE,
                file_url=file_url,
            )

        @pytest.mark.asyncio
        async def test_same_file_in_second_message_fail(
            self, auth_client_user_1, created_dialog_user1_user2, test_db
        ):
            """Тест: тот же file_url во втором сообщении -> 409, первое остаётся, второе не создаётся"""
            chat = created_dialog_user1_user2
            file_url = FileFactory.create_stored_file(
                f"user_files/chats/{chat.id}/file/uuid_once.txt"
            )
            first = await auth_client_user_1.post(
                TestMessages.create_message_url, data=self.file_data(chat, file_url)
            )
            HttpAssertions.assert_success_response(first, MessageResponse)

            second = await auth_client_user_1.post(
                TestMessages.create_message_url, data=self.file_data(chat, file_url)
            )

            HttpAssertions.assert_error_response(
                second, "Файл уже прикреплен к другому сообщению", 409
            )
            FilesAssertions.assert_file_exists_and_delete(file_url, chat.id)
            async for session in test_db.create_session():
                await MessageDatabaseAssertions.assert_messages_count(
                    session, 1, dialog_id=chat.id
                )

        @pytest.mark.asyncio
        async def test_other_user_cannot_reuse_file(
            self,
            auth_client_user_1,
            auth_client_user_2,
            created_dialog_user1_user2,
        ):
            """Тест: другой участник чата тоже не может повторно прикрепить этот файл"""
            chat = created_dialog_user1_user2
            file_url = FileFactory.create_stored_file(
                f"user_files/chats/{chat.id}/file/uuid_once.txt"
            )
            await auth_client_user_1.post(
                TestMessages.create_message_url, data=self.file_data(chat, file_url)
            )

            response = await auth_client_user_2.post(
                TestMessages.create_message_url, data=self.file_data(chat, file_url)
            )

            HttpAssertions.assert_error_response(
                response, "Файл уже прикреплен к другому сообщению", 409
            )
            FileFactory.cleanup_test_messages_files(chat.id)
            

        @pytest.mark.asyncio
        async def test_different_files_are_fine(
            self, auth_client_user_1, created_dialog_user1_user2
        ):
            """Тест: разные файлы прикрепляются к разным сообщениям без проблем"""
            chat = created_dialog_user1_user2
            for name in ("a", "b"):
                file_url = FileFactory.create_stored_file(
                    f"user_files/chats/{chat.id}/file/uuid_{name}.txt"
                )

                response = await auth_client_user_1.post(
                    TestMessages.create_message_url, data=self.file_data(chat, file_url)
                )

                HttpAssertions.assert_success_response(response, MessageResponse)
                FileFactory.cleanup_test_messages_files(chat.id)

        @pytest.mark.asyncio
        async def test_update_with_file_of_another_message_fail(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            created_message_in_dialog_1_2,
            test_db,
        ):
            """Тест: при редактировании нельзя подставить файл другого сообщения -> 409"""
            chat = created_dialog_user1_user2
            taken = FileFactory.create_stored_file(
                f"user_files/chats/{chat.id}/file/uuid_taken.txt"
            )
            await create_message(
                test_db,
                created_user_1,
                dialog=chat,
                content=None,
                message_type=MessageType.FILE,
                file_url=taken,
            )

            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=MessagesDataFactory.update_message_data(
                    created_message_in_dialog_1_2.id, file_url=taken
                ),
            )

            HttpAssertions.assert_error_response(
                response, "Файл уже прикреплен к другому сообщению", 409
            )
            FilesAssertions.assert_file_exists_and_delete(taken, chat.id)

        @pytest.mark.asyncio
        async def test_update_keeping_own_file_is_not_a_conflict(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: повторная передача собственного текущего файла не считается конфликтом"""
            chat = created_dialog_user1_user2
            own = FileFactory.create_stored_file(
                f"user_files/chats/{chat.id}/file/uuid_own.txt"
            )
            message = await create_message(
                test_db,
                created_user_1,
                dialog=chat,
                content="before",
                message_type=MessageType.FILE,
                file_url=own,
            )

            response = await auth_client_user_1.put(
                TestMessages.update_message_url,
                data=MessagesDataFactory.update_message_data(
                    message.id, file_url=own, content="after"
                ),
            )

            result = HttpAssertions.assert_success_response(
                response, MessageUpdateResponse
            )
            assert result.changes == {"content": "after"}
            FilesAssertions.assert_file_exists_and_delete(own, chat.id)

        @pytest.mark.asyncio
        async def test_file_can_be_attached_again_after_message_deletion(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: после удаления сообщения с файлом тот же путь можно прикрепить снова (если файл загружен заново)"""
            chat = created_dialog_user1_user2
            file_url = FileFactory.create_stored_file(
                f"user_files/chats/{chat.id}/file/uuid_gone.txt"
            )
            message = await create_message(
                test_db,
                created_user_1,
                dialog=chat,
                content=None,
                message_type=MessageType.FILE,
                file_url=file_url,
            )
            await auth_client_user_1.delete(TestMessages.delete_message_url(message.id))
            FileFactory.create_stored_file(file_url)  # файл загрузили заново

            response = await auth_client_user_1.post(
                TestMessages.create_message_url, data=self.file_data(chat, file_url)
            )

            HttpAssertions.assert_success_response(response, MessageResponse)
            FilesAssertions.assert_file_exists_and_delete(file_url, chat.id)
