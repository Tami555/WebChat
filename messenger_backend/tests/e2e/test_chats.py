from datetime import datetime, timedelta
import pytest
from uuid import UUID, uuid4

from src.schemas import DeleteChatMessagesResponse, MessageResponse, MessagesPageResponse
from tests.helpers.assertions import (
    HttpAssertions,
    MessageDatabaseAssertions,
    DialogDatabaseAssertions,
    GroupDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers import url_builder
from tests.helpers.factories import FileFactory
from tests.fixtures.messages import create_message, create_statuses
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
                    response=response, response_model=MessagesPageResponse
                ).items
                assert len(data) == 1
                message = data[0]
                assert message.content == "Hello from user 1 to user 2!"
                assert message.sender.username == UserDataFactory.user_1()["username"]

                async for session in test_db.create_session():
                    await MessageDatabaseAssertions.assert_message_is_read(
                        session, message.id, created_user_2.id
                    )

            @pytest.mark.asyncio
            async def test_get_messages_dialog_before_oldest_is_empty(
                self,
                auth_client_user_2,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """Тест: before = самое старое сообщение -> пустая страница, старше ничего нет"""
                oldest = created_multiple_messages_in_dialog_1_2[0]

                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "before": str(oldest.id)},
                )

                page = HttpAssertions.assert_success_response(
                    response=response, response_model=MessagesPageResponse
                )
                assert page.items == []
                assert page.has_more_before is False
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_get_messages_dialog_with_limit_one(
                self,
                auth_client_user_2,
                created_multiple_messages_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """
                Тест: получение сообщений с limit=1
                Ожидается: 1 сообщение (самое новое), старые остаются на следующих страницах
                """
                newest = created_multiple_messages_in_dialog_1_2[-1]

                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "limit": 1},
                )

                page = HttpAssertions.assert_success_response(
                    response=response, response_model=MessagesPageResponse
                )
                assert [message.id for message in page.items] == [newest.id]
                assert page.has_more_before is True
                assert page.has_more_after is False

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
            async def test_get_messages_dialog_limit_too_large(
                self,
                auth_client_user_2,
                created_dialog_user1_user2,
            ):
                """Тест: limit больше 100 (невалидное значение)"""
                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "limit": 101},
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
                    response=response, response_model=MessagesPageResponse
                ).items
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
            async def test_get_messages_group_before_oldest_is_empty(
                self,
                auth_client_user_2,
                created_multiple_messages_in_group_1_2_3,
                created_group_user1_user2_user3,
            ):
                """Тест: before = самое старое сообщение -> пустая страница, старше ничего нет"""
                oldest = created_multiple_messages_in_group_1_2_3[0]

                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_group_user1_user2_user3.id),
                    params={"chat_type": ChatType.GROUP, "before": str(oldest.id)},
                )

                page = HttpAssertions.assert_success_response(
                    response=response, response_model=MessagesPageResponse
                )
                assert page.items == []
                assert page.has_more_before is False
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_get_messages_group_with_limit_one(
                self,
                auth_client_user_2,
                created_multiple_messages_in_group_1_2_3,
                created_group_user1_user2_user3,
            ):
                """
                Тест: получение сообщений с limit=1
                Ожидается: 1 сообщение (самое новое), старые остаются на следующих страницах
                """
                newest = created_multiple_messages_in_group_1_2_3[-1]

                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_group_user1_user2_user3.id),
                    params={"chat_type": ChatType.GROUP, "limit": 1},
                )

                page = HttpAssertions.assert_success_response(
                    response=response, response_model=MessagesPageResponse
                )
                assert [message.id for message in page.items] == [newest.id]
                assert page.has_more_before is True
                assert page.has_more_after is False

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
            async def test_get_messages_group_limit_too_large(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
            ):
                """Тест: limit больше 100 (невалидное значение)"""
                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_group_user1_user2_user3.id),
                    params={"chat_type": ChatType.GROUP, "limit": 101},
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
            """Тесты для диалогов (идентично группам)"""

            @staticmethod
            async def add_media(test_db, sender, dialog, message_type, names):
                """Создаёт в диалоге сообщения с файлами указанного типа"""
                for name in names:
                    await create_message(
                        test_db,
                        sender,
                        dialog=dialog,
                        content=None,
                        message_type=message_type,
                        file_url=f"/test/{name}",
                    )

            @pytest.mark.asyncio
            async def test_get_dialog_media_newest_first(
                self,
                created_user_1,
                auth_client_user_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: медиа идут от новых к старым"""
                from src.schemas import MediaResponse

                now = datetime.now()
                for index, name in enumerate(["old.jpg", "middle.jpg", "new.jpg"]):
                    await create_message(
                        test_db,
                        created_user_1,
                        dialog=created_dialog_user1_user2,
                        content=None,
                        message_type=MessageType.IMAGE,
                        file_url=f"/test/{name}",
                        created_at=now - timedelta(minutes=10 - index),
                    )

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "type": "image"},
                )
                data = HttpAssertions.assert_success_response(response, MediaResponse)

                assert data.items == [
                    "/test/new.jpg",
                    "/test/middle.jpg",
                    "/test/old.jpg",
                ]

            @pytest.mark.asyncio
            async def test_get_dialog_media_both_interlocutors_see_the_same(
                self,
                created_user_1,
                auth_client_user_1,
                auth_client_user_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: оба собеседника видят одни и те же медиа диалога"""
                from src.schemas import MediaResponse

                await TestChats.TestGetChatMedia.TestDialog.add_media(
                    test_db,
                    created_user_1,
                    created_dialog_user1_user2,
                    MessageType.IMAGE,
                    ["a.jpg", "b.jpg"],
                )
                params = {"chat_type": ChatType.DIALOGS, "type": "image"}
                url = TestChats.get_media_url(created_dialog_user1_user2.id)

                first = await auth_client_user_1.get(url, params=params)
                second = await auth_client_user_2.get(url, params=params)

                assert (
                    HttpAssertions.assert_success_response(first, MediaResponse).items
                    == HttpAssertions.assert_success_response(second, MediaResponse).items
                )

            @pytest.mark.asyncio
            async def test_get_dialog_media_does_not_include_other_dialogs(
                self,
                created_user_1,
                auth_client_user_2,
                created_dialog_user1_user2,
                created_dialog_user1_user3,
                test_db,
            ):
                """Тест: медиа другого диалога в выдачу не попадают"""
                from src.schemas import MediaResponse

                add = TestChats.TestGetChatMedia.TestDialog.add_media
                await add(
                    test_db,
                    created_user_1,
                    created_dialog_user1_user2,
                    MessageType.IMAGE,
                    ["mine.jpg"],
                )
                await add(
                    test_db,
                    created_user_1,
                    created_dialog_user1_user3,
                    MessageType.IMAGE,
                    ["other.jpg"],
                )

                response = await auth_client_user_2.get(
                    TestChats.get_media_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "type": "image"},
                )
                data = HttpAssertions.assert_success_response(response, MediaResponse)

                assert data.items == ["/test/mine.jpg"]

            @pytest.mark.asyncio
            async def test_get_dialog_media_not_interlocutor(
                self,
                created_user_1,
                auth_client_user_3,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: посторонний не может получить медиа чужого диалога -> 403"""
                await TestChats.TestGetChatMedia.TestDialog.add_media(
                    test_db,
                    created_user_1,
                    created_dialog_user1_user2,
                    MessageType.IMAGE,
                    ["secret.jpg"],
                )

                response = await auth_client_user_3.get(
                    TestChats.get_media_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, "type": "image"},
                )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником данного диалога",
                    expected_status=403,
                )

            @pytest.mark.asyncio
            async def test_get_dialog_media_not_found(self, auth_client_user_1):
                """Тест: несуществующий диалог -> 404"""
                response = await auth_client_user_1.get(
                    TestChats.get_media_url(uuid4()),
                    params={"chat_type": ChatType.DIALOGS, "type": "image"},
                )

                HttpAssertions.assert_not_found_error(response, "Диалог не найден")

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

                page = HttpAssertions.assert_success_response(
                    response, MessagesPageResponse
                )
                assert page.items == []
                assert page.has_more_before is False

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

    class TestGetMessagesCursor:
        """Тесты курсорной пагинации сообщений чата (before / after / around)"""

        @staticmethod
        async def create_history(test_db, sender, count: int = 10, **chat):
            """История чата: count сообщений m0 (самое старое) ... m{count-1} (самое новое)"""
            start = datetime.now() - timedelta(minutes=count + 1)
            return [
                await create_message(
                    test_db,
                    sender,
                    content=f"m{i}",
                    created_at=start + timedelta(minutes=i),
                    **chat,
                )
                for i in range(count)
            ]

        @staticmethod
        async def get_page(client, chat_id, chat_type, **params):
            """GET сообщений чата, возвращает страницу (MessagesPageResponse)"""
            response = await client.get(
                TestChats.get_messages_url(chat_id),
                params={"chat_type": chat_type, **{k: str(v) for k, v in params.items()}},
            )
            return HttpAssertions.assert_success_response(
                response=response, response_model=MessagesPageResponse
            )

        @staticmethod
        def contents(page) -> list[str]:
            return [message.content for message in page.items]

        class TestLatest:
            """Без курсора: самые новые сообщения"""

            @pytest.mark.asyncio
            async def test_latest_messages_newest_first(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: без курсора приходят самые новые сообщения, от новых к старым"""
                await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS, limit=4
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m9", "m8", "m7", "m6"]
                assert page.has_more_before is True
                assert page.has_more_after is False

            @pytest.mark.asyncio
            async def test_limit_bigger_than_history(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: limit больше истории -> вся история, старше ничего нет"""
                await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS, limit=50
                )

                assert len(page.items) == 10
                assert page.has_more_before is False
                assert page.has_more_after is False

            @pytest.mark.asyncio
            async def test_limit_equals_history_size(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: limit ровно равен числу сообщений -> has_more_before=False"""
                await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, count=5, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS, limit=5
                )

                assert len(page.items) == 5
                assert page.has_more_before is False

            @pytest.mark.asyncio
            async def test_empty_chat(
                self, auth_client_user_2, created_dialog_user1_user2
            ):
                """Тест: пустой чат -> пустая страница без признаков продолжения"""
                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS
                )

                assert page.items == []
                assert page.has_more_before is False
                assert page.has_more_after is False

            @pytest.mark.asyncio
            async def test_other_chats_messages_are_not_returned(
                self,
                auth_client_user_2,
                created_user_1,
                created_dialog_user1_user2,
                created_dialog_user1_user3,
                test_db,
            ):
                """Тест: в странице только сообщения запрошенного чата"""
                await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, count=3, dialog=created_dialog_user1_user2
                )
                await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, count=4, dialog=created_dialog_user1_user3
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS
                )

                assert len(page.items) == 3

        class TestBefore:
            """Курсор before: сообщения старше указанного (подгрузка вверх)"""

            @pytest.mark.asyncio
            async def test_before_returns_older_messages(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: before=m6, limit=3 -> m5, m4, m3 (без самого m6)"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    before=history[6].id,
                    limit=3,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m5", "m4", "m3"]
                assert page.has_more_before is True
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_before_reaches_the_start_of_history(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: до начала истории осталось меньше limit -> has_more_before=False"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    before=history[1].id,
                    limit=5,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m0"]
                assert page.has_more_before is False

            @pytest.mark.asyncio
            async def test_walk_through_whole_history(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: постраничный обход before-курсором даёт всю историю без дублей и пропусков"""
                await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )
                chat_id = created_dialog_user1_user2.id
                collected = []

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, chat_id, ChatType.DIALOGS, limit=3
                )
                collected += TestChats.TestGetMessagesCursor.contents(page)
                while page.has_more_before:
                    page = await TestChats.TestGetMessagesCursor.get_page(
                        auth_client_user_2,
                        chat_id,
                        ChatType.DIALOGS,
                        before=page.items[-1].id,
                        limit=3,
                    )
                    collected += TestChats.TestGetMessagesCursor.contents(page)

                assert collected == [f"m{i}" for i in range(9, -1, -1)]

            @pytest.mark.asyncio
            async def test_messages_with_the_same_time_are_not_lost(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: сообщения с одинаковым created_at не теряются и не дублируются между страницами"""
                same_time = datetime.now() - timedelta(minutes=5)
                created = [
                    await create_message(
                        test_db,
                        created_user_1,
                        dialog=created_dialog_user1_user2,
                        content=f"same{i}",
                        created_at=same_time,
                    )
                    for i in range(7)
                ]
                chat_id = created_dialog_user1_user2.id
                collected = []

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, chat_id, ChatType.DIALOGS, limit=2
                )
                collected += [m.id for m in page.items]
                while page.has_more_before:
                    page = await TestChats.TestGetMessagesCursor.get_page(
                        auth_client_user_2,
                        chat_id,
                        ChatType.DIALOGS,
                        before=page.items[-1].id,
                        limit=2,
                    )
                    collected += [m.id for m in page.items]

                assert len(collected) == len(set(collected)) == 7
                assert set(collected) == {message.id for message in created}

        class TestAfter:
            """Курсор after: сообщения новее указанного (подгрузка вниз)"""

            @pytest.mark.asyncio
            async def test_after_returns_newer_messages_newest_first(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: after=m3, limit=3 -> ближайшие новее m3 (m4, m5, m6), но отдаются от новых к старым"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    after=history[3].id,
                    limit=3,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m6", "m5", "m4"]
                assert page.has_more_before is True
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_after_reaches_the_latest_message(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: до конца истории осталось меньше limit -> has_more_after=False"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    after=history[7].id,
                    limit=5,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m9", "m8"]
                assert page.has_more_after is False

            @pytest.mark.asyncio
            async def test_after_the_latest_message_is_empty(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: after = самое новое сообщение -> пустая страница"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    after=history[9].id,
                )

                assert page.items == []
                assert page.has_more_after is False

        class TestAround:
            """Курсор around: окно вокруг сообщения (прыжок к ответному сообщению)"""

            @pytest.mark.asyncio
            async def test_around_in_the_middle(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: around=m5, limit=5 -> m7, m6, m5, m4, m3 (2 новее, само сообщение, 2 старше)"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    around=history[5].id,
                    limit=5,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == [
                    "m7",
                    "m6",
                    "m5",
                    "m4",
                    "m3",
                ]
                assert page.has_more_before is True
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_around_even_limit(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: чётный limit - старых на одно сообщение больше, чем новых, всего ровно limit"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    around=history[5].id,
                    limit=4,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m6", "m5", "m4", "m3"]

            @pytest.mark.asyncio
            async def test_around_limit_one_returns_only_the_message(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: limit=1 -> только само сообщение, соседи есть с обеих сторон"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    around=history[5].id,
                    limit=1,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m5"]
                assert page.has_more_before is True
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_around_the_oldest_message(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: around = самое старое сообщение -> старше нет, новее есть"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    around=history[0].id,
                    limit=5,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m2", "m1", "m0"]
                assert page.has_more_before is False
                assert page.has_more_after is True

            @pytest.mark.asyncio
            async def test_around_the_newest_message(
                self, auth_client_user_2, created_user_1, created_dialog_user1_user2, test_db
            ):
                """Тест: around = самое новое сообщение -> новее нет, старше есть"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    around=history[9].id,
                    limit=5,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m9", "m8", "m7"]
                assert page.has_more_before is True
                assert page.has_more_after is False

            @pytest.mark.asyncio
            async def test_around_in_group(
                self,
                auth_client_user_2,
                created_user_1,
                created_group_user1_user2_user3,
                test_db,
            ):
                """Тест: around работает и в группе"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, group=created_group_user1_user2_user3
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_group_user1_user2_user3.id,
                    ChatType.GROUP,
                    around=history[4].id,
                    limit=3,
                )

                assert TestChats.TestGetMessagesCursor.contents(page) == ["m5", "m4", "m3"]

        class TestReplyMessage:
            """Ответное сообщение: id в reply_message (для прокрутки к исходному)"""

            @pytest.mark.asyncio
            async def test_reply_message_has_id(
                self,
                auth_client_user_2,
                created_user_1,
                created_dialog_user1_user2,
                created_message_in_dialog_1_2,
                test_db,
            ):
                """Тест: в reply_message есть id исходного сообщения, у обычных сообщений reply_message=None"""
                answer = await create_message(
                    test_db,
                    created_user_1,
                    dialog=created_dialog_user1_user2,
                    content="Answer",
                    reply_to_id=created_message_in_dialog_1_2.id,
                )

                page = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS
                )

                by_id = {message.id: message for message in page.items}
                assert by_id[answer.id].reply_message.id == created_message_in_dialog_1_2.id
                assert by_id[created_message_in_dialog_1_2.id].reply_message is None

            @pytest.mark.asyncio
            async def test_jump_to_reply_target(
                self,
                auth_client_user_2,
                created_user_1,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: по reply_message.id можно открыть окно вокруг исходного сообщения"""
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, created_user_1, dialog=created_dialog_user1_user2
                )
                await create_message(
                    test_db,
                    created_user_1,
                    dialog=created_dialog_user1_user2,
                    content="Answer to m2",
                    reply_to_id=history[2].id,
                )
                chat_id = created_dialog_user1_user2.id
                latest = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, chat_id, ChatType.DIALOGS, limit=3
                )
                target_id = latest.items[0].reply_message.id

                window = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, chat_id, ChatType.DIALOGS, around=target_id, limit=3
                )

                assert TestChats.TestGetMessagesCursor.contents(window) == ["m3", "m2", "m1"]

        class TestReadStatuses:
            """Прочитанными становятся только полученные сообщения"""

            @staticmethod
            async def create_unread_history(test_db, sender, reader, dialog, count=5):
                history = await TestChats.TestGetMessagesCursor.create_history(
                    test_db, sender, count=count, dialog=dialog
                )
                for message in history:
                    await create_statuses(test_db, message, not_read=[reader])
                return history

            @pytest.mark.asyncio
            async def test_only_returned_messages_become_read(
                self,
                auth_client_user_2,
                created_user_1,
                created_user_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: запрошены 2 новейших -> только они прочитаны, остальные ждут"""
                history = await TestChats.TestGetMessagesCursor.TestReadStatuses.create_unread_history(
                    test_db, created_user_1, created_user_2, created_dialog_user1_user2
                )

                await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, created_dialog_user1_user2.id, ChatType.DIALOGS, limit=2
                )

                async for session in test_db.create_session():
                    for index, is_read in enumerate([False, False, False, True, True]):
                        await MessageDatabaseAssertions.assert_message_status(
                            session, history[index].id, created_user_2.id, is_read=is_read
                        )

            @pytest.mark.asyncio
            async def test_loading_older_page_reads_it(
                self,
                auth_client_user_2,
                created_user_1,
                created_user_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: подгрузка более старой страницы помечает прочитанными и её сообщения"""
                history = await TestChats.TestGetMessagesCursor.TestReadStatuses.create_unread_history(
                    test_db, created_user_1, created_user_2, created_dialog_user1_user2
                )
                chat_id = created_dialog_user1_user2.id
                first = await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2, chat_id, ChatType.DIALOGS, limit=2
                )

                await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    chat_id,
                    ChatType.DIALOGS,
                    before=first.items[-1].id,
                    limit=2,
                )

                async for session in test_db.create_session():
                    for index, is_read in enumerate([False, True, True, True, True]):
                        await MessageDatabaseAssertions.assert_message_status(
                            session, history[index].id, created_user_2.id, is_read=is_read
                        )

            @pytest.mark.asyncio
            async def test_around_reads_only_the_window(
                self,
                auth_client_user_2,
                created_user_1,
                created_user_2,
                created_dialog_user1_user2,
                test_db,
            ):
                """Тест: прыжок к старому сообщению не сбрасывает непрочитанные за пределами окна"""
                history = await TestChats.TestGetMessagesCursor.TestReadStatuses.create_unread_history(
                    test_db, created_user_1, created_user_2, created_dialog_user1_user2
                )

                await TestChats.TestGetMessagesCursor.get_page(
                    auth_client_user_2,
                    created_dialog_user1_user2.id,
                    ChatType.DIALOGS,
                    around=history[2].id,
                    limit=3,
                )

                async for session in test_db.create_session():
                    for index, is_read in enumerate([False, True, True, True, False]):
                        await MessageDatabaseAssertions.assert_message_status(
                            session, history[index].id, created_user_2.id, is_read=is_read
                        )

        class TestErrors:
            """Ошибки курсорной пагинации"""

            @pytest.mark.asyncio
            @pytest.mark.parametrize(
                "cursors",
                [("before", "after"), ("before", "around"), ("after", "around"), ("before", "after", "around")],
            )
            async def test_only_one_cursor_allowed(
                self,
                auth_client_user_2,
                created_message_in_dialog_1_2,
                created_dialog_user1_user2,
                cursors,
            ):
                """Тест: больше одного курсора одновременно -> 422"""
                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={
                        "chat_type": ChatType.DIALOGS,
                        **{name: str(created_message_in_dialog_1_2.id) for name in cursors},
                    },
                )

                HttpAssertions.assert_error_response(
                    response,
                    "Можно передать только один из параметров: before, after, around",
                    422,
                )

            @pytest.mark.asyncio
            @pytest.mark.parametrize("cursor", ["before", "after", "around"])
            async def test_cursor_message_not_found(
                self, auth_client_user_2, created_dialog_user1_user2, cursor
            ):
                """Тест: курсор - несуществующее сообщение -> 404"""
                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, cursor: str(uuid4())},
                )

                HttpAssertions.assert_not_found_error(response, "Сообщение не найдено")

            @pytest.mark.asyncio
            @pytest.mark.parametrize("cursor", ["before", "after", "around"])
            async def test_cursor_from_another_chat(
                self,
                auth_client_user_1,
                created_user_1,
                created_dialog_user1_user2,
                created_dialog_user1_user3,
                test_db,
                cursor,
            ):
                """Тест: курсор - сообщение другого чата -> 404 (чужие сообщения не раскрываются)"""
                foreign = await create_message(
                    test_db, created_user_1, dialog=created_dialog_user1_user3
                )

                response = await auth_client_user_1.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, cursor: str(foreign.id)},
                )

                HttpAssertions.assert_not_found_error(response, "Сообщение не найдено")

            @pytest.mark.asyncio
            @pytest.mark.parametrize("cursor", ["before", "after", "around"])
            async def test_cursor_is_not_uuid(
                self, auth_client_user_2, created_dialog_user1_user2, cursor
            ):
                """Тест: курсор не UUID -> 422"""
                response = await auth_client_user_2.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={"chat_type": ChatType.DIALOGS, cursor: "123"},
                )

                HttpAssertions.assert_validation_error(response)

            @pytest.mark.asyncio
            async def test_cursor_does_not_bypass_membership(
                self,
                auth_client_user_3,
                created_message_in_dialog_1_2,
                created_dialog_user1_user2,
            ):
                """Тест: посторонний не получит сообщения чужого диалога даже с корректным курсором -> 403"""
                response = await auth_client_user_3.get(
                    TestChats.get_messages_url(created_dialog_user1_user2.id),
                    params={
                        "chat_type": ChatType.DIALOGS,
                        "around": str(created_message_in_dialog_1_2.id),
                    },
                )

                HttpAssertions.assert_error_response(
                    response, "Вы не являетесь участником данного диалога", 403
                )
