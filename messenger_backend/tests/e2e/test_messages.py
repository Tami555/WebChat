import pytest
from uuid import UUID, uuid4
from pathlib import Path

from src.schemas.enums import ChatType, MessageType
from tests.helpers.assertions import (
    HttpAssertions,
    MessageDatabaseAssertions,
    GroupDatabaseAssertions,
    DialogDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers import url_builder
from tests.fixtures.data import MessagesDataFactory
from tests.helpers.factories import FileFactory


class TestMessages:
    """Тесты сообщений"""

    create_message_url = url_builder.messages("create")

    @staticmethod
    def get_messages_url(chat_id: UUID):
        return url_builder.chats(str(chat_id), "messages")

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
                    assert result["status"] == "created"
                    assert "message_id" in result

                    # Проверяем, что сообщение создано
                    async for session in test_db.create_session():
                        message = await MessageDatabaseAssertions.assert_message_exists(
                            session=session,
                            message_id=result["message_id"],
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
                            message_id=result["message_id"],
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
                            message_id=result["message_id"],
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
                            message_id=result["message_id"],
                            reply_to_id=reply_to_id,
                            content=data["content"],
                        )
                        await MessageDatabaseAssertions.assert_sticker_message(
                            session=session,
                            message_id=result["message_id"],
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
                    assert result["status"] == "created"
                    assert "message_id" in result

                    # Проверяем, что сообщение создано
                    async for session in test_db.create_session():
                        message = await MessageDatabaseAssertions.assert_message_exists(
                            session=session,
                            message_id=result["message_id"],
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
                            message_id=result["message_id"],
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
                            message_id=result["message_id"],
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
                            message_id=result["message_id"],
                            reply_to_id=reply_to_id,
                            content=data["content"],
                        )
                        await MessageDatabaseAssertions.assert_sticker_message(
                            session=session,
                            message_id=result["message_id"],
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
                        expected_message="Для типа сообщения file, необходимо указать данные message_file",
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
                        message_id=result["message_id"],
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
                        message_id=result["message_id"],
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
                        message_id=result["message_id"],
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
