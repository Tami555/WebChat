import pytest
from uuid import UUID, uuid4

from src.schemas import DeleteChatMessagesResponse, MessageResponse
from tests.helpers.assertions import (
    HttpAssertions,
    MessageDatabaseAssertions,
    DialogDatabaseAssertions,
    GroupDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers import url_builder
from tests.helpers.factories import FileFactory
from tests.fixtures.messages import create_message
from tests.fixtures.data import UserDataFactory
from src.schemas.enums import ChatType, MessageType


class TestChats:
    """Тесты чатов"""

    # URLs
    get_chats_url = url_builder.chats("/")

    @staticmethod
    def get_messages_url(chat_id: UUID):
        return url_builder.chats(str(chat_id), "messages")

    @staticmethod
    def get_media_url(chat_id: UUID):
        return url_builder.chats(str(chat_id), "media")

    @staticmethod
    def delete_messages_url(chat_id: UUID):
        return url_builder.chats(str(chat_id), "messages", "dev")

    class TestGetChats:
        """Тесты получения списка чатов"""

        @pytest.mark.asyncio
        async def test_get_chats_empty(self, auth_client_user_1):
            """Тест на получение пустого списка чатов"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_1.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert data.dialogs == []
            assert data.groups == []

        @pytest.mark.asyncio
        async def test_get_chats_with_one_dialog(
            self, auth_client_user_1, created_dialog_user1_user2
        ):
            """Тест на получение списка с одним диалогом"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_1.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.id == created_dialog_user1_user2.id
            assert dialog.unread_count_message == 0
            assert dialog.last_message is None
            assert data.groups == []

        @pytest.mark.asyncio
        async def test_get_chats_with_one_group(
            self, auth_client_user_1, created_group_user1_user2_user3
        ):
            """Тест на получение списка с одной группой"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_1.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.id == created_group_user1_user2_user3.id
            assert group.unread_count_message == 0
            assert group.last_message is None
            assert data.dialogs == []

        @pytest.mark.asyncio
        async def test_get_chats_with_dialog_and_group(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            created_group_user1_user2_user3,
        ):
            """Тест на получение списка с диалогом и группой (без сообщений)"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_1.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            assert data.dialogs[0].id == created_dialog_user1_user2.id

            assert len(data.groups) == 1
            assert data.groups[0].id == created_group_user1_user2_user3.id

        @pytest.mark.asyncio
        async def test_get_chats_with_read_messages_in_dialog(
            self, auth_client_user_2, created_read_message_statuses_in_dialog_1_2
        ):
            """Тест на получение списка с прочитанными сообщениями в диалоге"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)

            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.unread_count_message == 0
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

        @pytest.mark.asyncio
        async def test_get_chats_with_read_messages_in_group(
            self, auth_client_user_2, created_read_message_statuses_in_group_1_2_3
        ):
            """Тест на получение списка с прочитанными сообщениями в группе"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)

            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.unread_count_message == 0
            assert group.last_message is not None
            assert group.last_message.content == "Hello from user 1 in group!"

        @pytest.mark.asyncio
        async def test_get_chats_with_read_messages_in_dialog_and_group(
            self,
            auth_client_user_2,
            created_read_message_statuses_in_dialog_1_2,
            created_read_message_statuses_in_group_1_2_3,
        ):
            """Тест на получение списка с прочитанными сообщениями в диалоге и группе"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.unread_count_message == 0
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.unread_count_message == 0
            assert group.last_message is not None
            assert group.last_message.content == "Hello from user 1 in group!"

        @pytest.mark.asyncio
        async def test_get_chats_with_unread_messages_in_dialog(
            self, auth_client_user_2, created_not_read_message_statuses_in_dialog_1_2
        ):
            """Тест на получение списка с непрочитанными сообщениями в диалоге"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)

            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.unread_count_message == 1
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

        @pytest.mark.asyncio
        async def test_get_chats_with_unread_messages_in_group(
            self, auth_client_user_2, created_not_read_message_statuses_in_group_1_2_3
        ):
            """Тест на получение списка с непрочитанными сообщениями в группе"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)

            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.unread_count_message == 1
            assert group.last_message is not None
            assert group.last_message.content == "Hello from user 1 in group!"

        @pytest.mark.asyncio
        async def test_get_chats_with_unread_messages_in_dialog_and_group(
            self,
            auth_client_user_2,
            created_not_read_message_statuses_in_dialog_1_2,
            created_not_read_message_statuses_in_group_1_2_3,
        ):
            """Тест на получение списка с непрочитанными сообщениями в диалоге и группе"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.unread_count_message == 1
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.unread_count_message == 1
            assert group.last_message is not None
            assert group.last_message.content == "Hello from user 1 in group!"

        @pytest.mark.asyncio
        async def test_get_chats_with_read_messages_in_dialog_and_unread_messages_in_group(
            self,
            auth_client_user_2,
            created_read_message_statuses_in_dialog_1_2,
            created_not_read_message_statuses_in_group_1_2_3,
        ):
            """Тест на получение списка с прочитанными сообщениями в диалоге и непрочитанными группе"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.unread_count_message == 0
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.unread_count_message == 1
            assert group.last_message is not None
            assert group.last_message.content == "Hello from user 1 in group!"

        @pytest.mark.asyncio
        async def test_get_chats_with_unread_messages_in_dialog_and_read_messages_in_group(
            self,
            auth_client_user_2,
            created_not_read_message_statuses_in_dialog_1_2,
            created_read_message_statuses_in_group_1_2_3,
        ):
            """Тест на получение списка с непрочитанными сообщениями в диалоге и прочитанными группе"""
            from src.schemas import AllChatsResponse

            response = await auth_client_user_2.get(TestChats.get_chats_url)
            data = HttpAssertions.assert_success_response(
                response=response,
                response_model=AllChatsResponse,
            )
            assert len(data.dialogs) == 1
            dialog = data.dialogs[0]
            assert dialog.unread_count_message == 1
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

            assert len(data.groups) == 1
            group = data.groups[0]
            assert group.unread_count_message == 0
            assert group.last_message is not None
            assert group.last_message.content == "Hello from user 1 in group!"

        @pytest.mark.asyncio
        async def test_get_chats_unauthorized_error(self, client):
            """Тест на получение чатов без авторизации"""
            response = await client.get(TestChats.get_chats_url)

            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
            )

        @pytest.mark.asyncio
        async def test_get_chats_with_invalid_token(self, client):
            """Тест на получение чатов с невалидным токеном"""
            client.headers["Authorization"] = "Bearer invalid_token"
            response = await client.get(TestChats.get_chats_url)

            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Невалидный токен",
            )

    class TestGetChatMessages:
        """Тесты получения сообщений чата"""

        class TestDialog:
            """Тесты для диалогов"""

            @pytest.mark.asyncio
            async def test_get_messages_dialog_success(
                self,
                test_db,
                auth_client_user_2,
                created_user_2,
                created_not_read_message_statuses_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """
                Тест: успешное получение сообщений из диалога
                Ожидается: 1 сообщение, статус стал прочитанным
                """
                from src.schemas import MessageResponse

                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url, params={"chat_type": ChatType.DIALOGS}
                )
                data = HttpAssertions.assert_success_response(
                    response=response, response_model=MessageResponse, is_list=True
                )
                assert len(data) == 1
                message = data[0]
                assert message.content == "Hello from user 1 to user 2!"
                assert message.sender.username == UserDataFactory.user_1()["username"]

                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_is_read(
                        session, message.id, created_user_2.id
                    )

            @pytest.mark.asyncio
            async def test_get_messages_dialog_with_pagination(
                self,
                auth_client_user_2,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """
                Тест: получение сообщений с пагинацией (page=2, limit=3)
                Ожидается: пустой список (всего 3 сообщения)
                """
                from src.schemas import MessageResponse

                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.DIALOGS,
                        "page": 2,
                        "limit": 3,
                    },
                )
                data = HttpAssertions.assert_success_response(
                    response=response, response_model=MessageResponse, is_list=True
                )
                assert len(data) == 0

            @pytest.mark.asyncio
            async def test_get_messages_dialog_with_limit_one(
                self,
                auth_client_user_2,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """
                Тест: получение сообщений с limit=1
                Ожидается: 1 сообщение (последнее)
                """
                from src.schemas import MessageResponse

                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.DIALOGS,
                        "page": 1,
                        "limit": 1,
                    },
                )
                data = HttpAssertions.assert_success_response(
                    response=response, response_model=MessageResponse, is_list=True
                )
                assert len(data) == 1
                # assert data[0].content == "Message 3 from user 1 to user 2!"

            @pytest.mark.asyncio
            async def test_get_messages_dialog_wrong_type(
                self, auth_client_user_2, created_dialog_user1_user2
            ):
                """Тест: передача неверного типа чата (group вместо dialog)"""
                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={"chat_type": ChatType.GROUP},
                )
                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Группа не найдена",
                )

            @pytest.mark.asyncio
            async def test_get_messages_dialog_not_member(
                self,
                auth_client_user_2,
                created_dialog_user1_user3,
            ):
                """Тест: пользователь не является участником диалога"""
                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={"chat_type": ChatType.DIALOGS},
                )
                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником данного диалога",
                    expected_status=403,
                )

            @pytest.mark.asyncio
            async def test_get_messages_dialog_page_zero(
                self,
                auth_client_user_2,
                created_dialog_user1_user2,
            ):
                """Тест: page=0 (невалидное значение)"""
                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.DIALOGS,
                        "page": 0,
                    },
                )
                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_get_messages_dialog_limit_zero(
                self,
                auth_client_user_2,
                created_dialog_user1_user2,
            ):
                """Тест: limit=0 (невалидное значение)"""
                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.DIALOGS,
                        "limit": 0,
                    },
                )
                HttpAssertions.assert_validation_error(response)

        class TestGroup:
            """Тесты для групп"""

            @pytest.mark.asyncio
            async def test_get_messages_group_success(
                self,
                test_db,
                auth_client_user_2,
                created_user_2,
                created_group_user1_user2_user3,
                created_not_read_message_statuses_in_group_1_2_3,
            ):
                """
                Тест: успешное получение сообщений из группы
                Ожидается: 1 сообщение, статус стал прочитанным
                """
                from src.crud.messages import MessageCRUD
                from src.schemas import MessageResponse

                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user2_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url, params={"chat_type": ChatType.GROUP}
                )
                data = HttpAssertions.assert_success_response(
                    response=response, response_model=MessageResponse, is_list=True
                )
                assert len(data) == 1
                message = data[0]
                assert message.content == "Hello from user 1 in group!"
                assert message.sender.username == UserDataFactory.user_1()["username"]

                # Проверяем, что сообщение отмечено как прочитанное
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_is_read(
                        session, message.id, created_user_2.id
                    )

            @pytest.mark.asyncio
            async def test_get_messages_group_with_pagination(
                self,
                auth_client_user_2,
                created_multiple_messages_in_group_1_2_3,
                created_group_user1_user2_user3,
            ):
                """Тест: получение сообщений с пагинацией (page=2, limit=3)"""
                from src.schemas import MessageResponse

                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user2_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.GROUP,
                        "page": 2,
                        "limit": 3,
                    },
                )
                data = HttpAssertions.assert_success_response(
                    response=response, response_model=MessageResponse, is_list=True
                )
                assert len(data) == 0

            @pytest.mark.asyncio
            async def test_get_messages_group_with_limit_one(
                self,
                auth_client_user_2,
                created_multiple_messages_in_group_1_2_3,
                created_group_user1_user2_user3,
            ):
                """
                Тест: получение сообщений с limit=1
                Ожидается: 1 сообщение (последнее)
                """
                from src.schemas import MessageResponse

                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user2_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.GROUP,
                        "page": 1,
                        "limit": 1,
                    },
                )
                data = HttpAssertions.assert_success_response(
                    response=response, response_model=MessageResponse, is_list=True
                )
                assert len(data) == 1
                # assert data[0].content == "Group message 3!"

            @pytest.mark.asyncio
            async def test_get_messages_group_wrong_type(
                self, auth_client_user_2, created_group_user1_user2_user3
            ):
                """Тест: передача неверного типа чата (dialog вместо group)"""
                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user2_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={"chat_type": ChatType.DIALOGS},
                )
                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Диалог не найден",
                )

            @pytest.mark.asyncio
            async def test_get_messages_group_not_member(
                self,
                auth_client_user_2,
                created_group_user1_user3,
            ):
                """Тест: пользователь не является участником диалога"""
                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={"chat_type": ChatType.GROUP},
                )
                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником группы",
                    expected_status=403,
                )

            @pytest.mark.asyncio
            async def test_get_messages_group_page_zero(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
            ):
                """Тест: page=0 (невалидное значение)"""
                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user2_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.GROUP,
                        "page": 0,
                    },
                )
                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_get_messages_group_limit_zero(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
            ):
                """Тест: limit=0 (невалидное значение)"""
                get_messages_url = TestChats.get_messages_url(
                    created_group_user1_user2_user3.id
                )
                response = await auth_client_user_2.get(
                    get_messages_url,
                    params={
                        "chat_type": ChatType.GROUP,
                        "limit": 0,
                    },
                )
                HttpAssertions.assert_validation_error(response)

        class TestCommon:
            """Общие тесты для всех чатов"""

            @pytest.mark.asyncio
            async def test_get_messages_unauthorized(
                self,
                client,
                created_dialog_user1_user2,
            ):
                """Тест: получение сообщений без авторизации"""
                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await client.get(
                    get_messages_url, params={"chat_type": ChatType.DIALOGS}
                )
                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
                )

            @pytest.mark.asyncio
            async def test_get_messages_invalid_token(
                self,
                client,
                created_dialog_user1_user2,
            ):
                """Тест: получение сообщений с невалидным токеном"""
                client.headers["Authorization"] = "Bearer invalid_token"

                get_messages_url = TestChats.get_messages_url(
                    created_dialog_user1_user2.id
                )
                response = await client.get(
                    get_messages_url, params={"chat_type": ChatType.DIALOGS}
                )
                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Невалидный токен",
                )

            @pytest.mark.asyncio
            async def test_get_messages_non_existent_chat(
                self,
                auth_client_user_1,
            ):
                """Тест: получение сообщений из несуществующего чата"""
                get_messages_url = TestChats.get_messages_url(uuid4())
                response = await auth_client_user_1.get(
                    get_messages_url, params={"chat_type": ChatType.DIALOGS}
                )
                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Диалог не найден",
                )

    class TestGetChatMedia:
        """Тесты получения медиа-файлов чата"""

        class TestGroup:
            """Тесты для групп"""

            @pytest.mark.asyncio
            async def test_get_group_media_images_success(
                self,
                created_user_1,
                auth_client_user_2,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: получение медиа-картинок группы"""
                from src.schemas import MediaResponse
                from src.crud.messages import MessageCRUD
                from src.models.messages import Messages

                group_id = created_group_user1_user2_user3.id

                # Создаем 2 картинки и 1 файл
                async for session in test_db.create_session():
                    for i in range(2):
                        msg = Messages(
                            sender_id=created_user_1.id,
                            group_id=group_id,
                            type=MessageType.IMAGE,
                            file_url=f"/test/image_{i}.jpg",
                        )
                        await MessageCRUD.create_message(msg, session)

                    msg_file = Messages(
                        sender_id=created_user_1.id,
                        group_id=group_id,
                        type=MessageType.FILE,
                        file_url="/test/file.txt",
                    )
                    await MessageCRUD.create_message(msg_file, session)

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(group_id),
                    params={"chat_type": ChatType.GROUP, "type": "image"},
                )
                data = HttpAssertions.assert_success_response(response, MediaResponse)

                assert data.total == 2
                assert len(data.items) == 2
                assert "/test/image_0.jpg" in data.items
                assert "/test/image_1.jpg" in data.items
                assert data.page == 1
                assert data.limit == 50

            @pytest.mark.asyncio
            async def test_get_group_media_with_pagination(
                self,
                created_user_1,
                auth_client_user_2,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: пагинация медиа группы"""
                from src.schemas import MediaResponse
                from src.crud.messages import MessageCRUD
                from src.models.messages import Messages

                group_id = created_group_user1_user2_user3.id

                # Создаем 3 файла
                async for session in test_db.create_session():
                    for i in range(3):
                        msg = Messages(
                            sender_id=created_user_1.id,
                            group_id=group_id,
                            type=MessageType.FILE,
                            file_url=f"/test/file_{i}.txt",
                        )
                        await MessageCRUD.create_message(msg, session)

                # Запрашиваем 2-ю страницу по 2 элемента
                response = await auth_client_user_2.get(
                    TestChats.get_media_url(group_id),
                    params={
                        "chat_type": ChatType.GROUP,
                        "type": "file",
                        "page": 2,
                        "limit": 2,
                    },
                )
                data = HttpAssertions.assert_success_response(response, MediaResponse)

                assert data.total == 3
                assert len(data.items) == 1
                assert data.page == 2
                assert data.limit == 2

            @pytest.mark.asyncio
            async def test_get_private_group_media_not_member(
                self,
                auth_client_user_2,
                created_private_group_user1_user3,
            ):
                """Тест: не-участник не может получить медиа приватной группы"""
                group_id = created_private_group_user1_user3.id

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(group_id),
                    params={"chat_type": ChatType.GROUP, "type": "image"},
                )
                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником группы",
                    expected_status=403,
                )

            @pytest.mark.asyncio
            async def test_get_group_media_empty(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
            ):
                """Тест: пустой список медиа (нет сообщений такого типа)"""
                from src.schemas import MediaResponse

                group_id = created_group_user1_user2_user3.id

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(group_id),
                    params={"chat_type": ChatType.GROUP, "type": "voice"},
                )
                data = HttpAssertions.assert_success_response(response, MediaResponse)

                assert data.total == 0
                assert data.items == []

        class TestDialog:
            """Тесты для диалогов"""

            @pytest.mark.asyncio
            async def test_get_dialog_media_empty(
                self,
                auth_client_user_2,
                created_dialog_user1_user2,
            ):
                """Тест: медиа диалога пока не реализованы - всегда пустой список

                TODO: когда появится логика медиа в диалогах, заменить на реальные проверки
                """
                from src.schemas import MediaResponse

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "type": "image"},
                )
                data = HttpAssertions.assert_success_response(response, MediaResponse)

                assert data.total == 0
                assert data.items == []

        class TestCommon:
            """Общие тесты для всех чатов"""

            @pytest.mark.asyncio
            async def test_get_media_invalid_type(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
            ):
                """Тест: неверный тип медиа"""
                group_id = created_group_user1_user2_user3.id

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(group_id),
                    params={"chat_type": ChatType.GROUP, "type": "invalid_type"},
                )
                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_get_media_unauthorized(
                self,
                client,
                created_group_user1_user2_user3,
            ):
                """Тест: без авторизации"""
                group_id = created_group_user1_user2_user3.id

                response = await client.get(
                    TestChats.get_media_url(group_id),
                    params={"chat_type": ChatType.GROUP, "type": "image"},
                )
                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
                )

    class TestDeleteChatMessages:
        """Тесты удаления всех сообщений чата (эндпоинт для разработчиков)"""

        class TestGroup:
            """Очистка группы (только админ)"""

            @pytest.mark.asyncio
            async def test_admin_clears_group(
                self,
                auth_client_user_1,
                created_multiple_messages_in_group_1_2_3,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: админ удаляет все сообщения группы, сама группа остаётся"""
                group_id = created_group_user1_user2_user3.id

                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(group_id),
                    params={"chat_type": ChatType.GROUP},
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteChatMessagesResponse
                )
                assert result.chat_id == group_id
                assert result.chat_type == ChatType.GROUP
                assert result.deleted_messages == 3
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_messages_count(
                        session, 0, group_id=group_id
                    )
                    await GroupDatabaseAssertions.assert_group_exists(
                        session, group_id, "Test Group", created_group_user1_user2_user3.created_by
                    )
                    await GroupDatabaseAssertions.assert_no_last_message(session, group_id)

            @pytest.mark.asyncio
            async def test_non_creator_admin_can_clear_group(
                self,
                auth_client_user_2,
                created_user_1,
                group_with_roles,
                test_db,
            ):
                """Тест: назначенный админ (не создатель) тоже может очистить группу"""
                await create_message(test_db, created_user_1, group=group_with_roles)

                response = await auth_client_user_2.delete(
                    TestChats.delete_messages_url(group_with_roles.id),
                    params={"chat_type": ChatType.GROUP},
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteChatMessagesResponse
                )
                assert result.deleted_messages == 1

            @pytest.mark.asyncio
            async def test_member_cannot_clear_group(
                self,
                auth_client_user_2,
                created_multiple_messages_in_group_1_2_3,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: обычный участник не может очистить группу -> 403, сообщения остаются"""
                group_id = created_group_user1_user2_user3.id

                response = await auth_client_user_2.delete(
                    TestChats.delete_messages_url(group_id),
                    params={"chat_type": ChatType.GROUP},
                )

                HttpAssertions.assert_error_response(
                    response, "Только администратор группы может выполнять это действие", 403
                )
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_messages_count(
                        session, 3, group_id=group_id
                    )

            @pytest.mark.asyncio
            async def test_not_a_member_cannot_clear_group(
                self, auth_client_user_2, created_group_user1_user3
            ):
                """Тест: не участник группы не может её очистить -> 403"""
                response = await auth_client_user_2.delete(
                    TestChats.delete_messages_url(created_group_user1_user3.id),
                    params={"chat_type": ChatType.GROUP},
                )

                HttpAssertions.assert_error_response(
                    response, "Только администратор группы может выполнять это действие", 403
                )

            @pytest.mark.asyncio
            async def test_group_not_found(self, auth_client_user_1):
                """Тест: несуществующая группа -> 404"""
                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(uuid4()),
                    params={"chat_type": ChatType.GROUP},
                )

                HttpAssertions.assert_not_found_error(response, "Группа не найдена")

        class TestDialog:
            """Очистка диалога (любой из двух собеседников)"""

            @pytest.mark.asyncio
            @pytest.mark.parametrize("first_is_sender", [True, False])
            async def test_interlocutor_clears_dialog(
                self,
                first_is_sender,
                auth_client_user_1,
                auth_client_user_2,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: любой из собеседников удаляет все сообщения диалога, диалог остаётся"""
                client = auth_client_user_1 if first_is_sender else auth_client_user_2
                dialog_id = created_dialog_user1_user2.id

                response = await client.delete(
                    TestChats.delete_messages_url(dialog_id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteChatMessagesResponse
                )
                assert result.chat_id == dialog_id
                assert result.chat_type == ChatType.DIALOGS
                assert result.deleted_messages == 3
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_messages_count(
                        session, 0, dialog_id=dialog_id
                    )
                    await DialogDatabaseAssertions.assert_no_last_message(session, dialog_id)

            @pytest.mark.asyncio
            async def test_not_an_interlocutor_cannot_clear_dialog(
                self,
                auth_client_user_3,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: посторонний не может очистить чужой диалог -> 403, сообщения остаются"""
                response = await auth_client_user_3.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                HttpAssertions.assert_error_response(
                    response, "Вы не являетесь участником данного диалога", 403
                )
                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_messages_count(
                        session, 3, dialog_id=created_dialog_user1_user2.id
                    )

            @pytest.mark.asyncio
            async def test_dialog_not_found(self, auth_client_user_1):
                """Тест: несуществующий диалог -> 404"""
                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(uuid4()),
                    params={"chat_type": ChatType.DIALOGS},
                )

                HttpAssertions.assert_not_found_error(response, "Диалог не найден")

        class TestWhatIsDeleted:
            """Что именно удаляется при очистке чата"""

            @pytest.mark.asyncio
            async def test_empty_chat(
                self, auth_client_user_1, created_dialog_user1_user2
            ):
                """Тест: очистка пустого чата -> 200, удалено 0 сообщений"""
                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteChatMessagesResponse
                )
                assert result.deleted_messages == 0

            @pytest.mark.asyncio
            async def test_statuses_are_deleted(
                self,
                auth_client_user_1,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: вместе с сообщениями удаляются статусы чтения"""
                await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                async for session in test_db.create_session():
                    for message in created_multiple_messages_in_dialog_1_2:
                        await MessageDatabaseAssertions.assert_no_message_statuses(
                            session, message.id
                        )

            @pytest.mark.asyncio
            async def test_files_are_deleted(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: все файлы чата удаляются из хранилища"""
                chat_id = created_dialog_user1_user2.id
                for name in ("first", "second"):
                    file_url = FileFactory.create_stored_file(
                        f"user_files/chats/{chat_id}/file/uuid_{name}.txt"
                    )
                    await create_message(
                        test_db,
                        created_user_1,
                        dialog=created_dialog_user1_user2,
                        content=None,
                        message_type=MessageType.FILE,
                        file_url=file_url,
                    )

                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(chat_id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                result = HttpAssertions.assert_success_response(
                    response, DeleteChatMessagesResponse
                )
                assert result.deleted_messages == 2
                FilesAssertions.assert_chat_files_dir_not_exists(chat_id)

            @pytest.mark.asyncio
            async def test_other_chats_are_not_affected(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                created_dialog_user1_user3,
                test_db,
            ):
                """Тест: сообщения и файлы другого чата остаются нетронутыми"""
                other_chat_id = created_dialog_user1_user3.id
                other_file = FileFactory.create_stored_file(
                    f"user_files/chats/{other_chat_id}/file/uuid_keep.txt"
                )
                await create_message(test_db, created_user_1, dialog=created_dialog_user1_user2)
                other_message = await create_message(
                    test_db,
                    created_user_1,
                    dialog=created_dialog_user1_user3,
                    content=None,
                    message_type=MessageType.FILE,
                    file_url=other_file,
                )

                await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_messages_count(
                        session, 1, dialog_id=other_chat_id
                    )
                    await DialogDatabaseAssertions.assert_last_message(
                        session, other_chat_id, other_message.id
                    )
                FilesAssertions.assert_file_exists_and_delete(other_file, other_chat_id)
                
            @pytest.mark.asyncio
            async def test_chat_messages_are_empty_after_clearing(
                self,
                auth_client_user_1,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """Тест: после очистки история чата пуста"""
                await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                response = await auth_client_user_1.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                messages = HttpAssertions.assert_success_response(
                    response, MessageResponse, is_list=True
                )
                assert messages == []

            @pytest.mark.asyncio
            async def test_chat_is_usable_after_clearing(
                self,
                auth_client_user_1,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: после очистки в чат можно снова писать, новое сообщение становится последним"""
                from tests.fixtures.data import MessagesDataFactory

                await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )
                data = MessagesDataFactory.create_message_data(
                    chat_type=ChatType.DIALOGS,
                    chat_id=str(created_dialog_user1_user2.id),
                )

                response = await auth_client_user_1.post(
                    url_builder.messages("create", "dev"), data=data
                )

                new_message = HttpAssertions.assert_success_response(
                    response, MessageResponse
                )
                async for session in test_db.create_session():
                    await DialogDatabaseAssertions.assert_last_message(
                        session, created_dialog_user1_user2.id, new_message.id
                    )

        class TestErrors:
            """Ошибки запроса"""

            @pytest.mark.asyncio
            async def test_chat_type_is_required(
                self, auth_client_user_1, created_dialog_user1_user2
            ):
                """Тест: без chat_type -> 422"""
                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id)
                )

                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_invalid_chat_type(
                self, auth_client_user_1, created_dialog_user1_user2
            ):
                """Тест: неизвестный chat_type -> 422"""
                response = await auth_client_user_1.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": "channel"},
                )

                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_invalid_chat_id(self, auth_client_user_1):
                """Тест: chat_id не UUID -> 422"""
                response = await auth_client_user_1.delete(
                    url_builder.chats("not-a-uuid", "messages", "dev"),
                    params={"chat_type": ChatType.DIALOGS},
                )

                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_unauthorized(self, client, created_dialog_user1_user2):
                """Тест: без авторизации -> 401"""
                response = await client.delete(
                    TestChats.delete_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS},
                )

                HttpAssertions.assert_unauthorized_error(
                    response, "Вы не авторизованы! Войдите пожалуйста в аккаунт"
                )
