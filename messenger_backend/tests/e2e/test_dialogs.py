import pytest
from uuid import uuid4

from src.models import Dialogs
from src.schemas import ChatResponse, DialogDetailResponse, DeleteDialogResponse
from src.schemas.enums import ChatType, MessageType
from tests.helpers.assertions import (
    HttpAssertions,
    DatabaseAssertions,
    DialogDatabaseAssertions,
    MessageDatabaseAssertions,
    FilesAssertions,
)
from tests.helpers.factories import FileFactory
from tests.helpers.url_builder import url_builder
from tests.fixtures.data import UserDataFactory, DialogDataFactory, MessagesDataFactory
from tests.fixtures.messages import create_message


class TestDialogs:
    """Тесты диалогов"""

    # URLs
    get_dialogs_url = url_builder.dialogs("chats")
    create_dialog_url = url_builder.dialogs("create")

    @staticmethod
    def delete_dialog_url(dialog_id):
        return url_builder.dialogs(str(dialog_id), "dev")

    class TestGetDialogs:
        """Тесты получения списка диалогов"""

        @pytest.mark.asyncio
        async def test_get_dialogs_empty(self, auth_client_user_1):
            """Тест: получение списка диалогов у пользователя без диалогов"""
            response = await auth_client_user_1.get(TestDialogs.get_dialogs_url)
            data = HttpAssertions.assert_success_response(
                response=response, response_model=ChatResponse, is_list=True
            )
            assert data == []

        @pytest.mark.asyncio
        async def test_get_dialogs_with_one_dialog(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
        ):
            """Тест: получение списка диалогов с одним диалогом"""
            response = await auth_client_user_1.get(TestDialogs.get_dialogs_url)
            data = HttpAssertions.assert_success_response(
                response=response, response_model=ChatResponse, is_list=True
            )
            assert len(data) == 1
            dialog = data[0]
            assert dialog.id == created_dialog_user1_user2.id
            assert dialog.unread_count_message == 0
            assert dialog.last_message is None
            # Проверяем, что заголовок = username собеседника (user2)
            user2_data = UserDataFactory.user_2()
            assert dialog.title == user2_data["username"]

        @pytest.mark.asyncio
        async def test_get_dialogs_with_two_dialogs(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            created_dialog_user1_user3,
        ):
            """Тест: получение списка диалогов с двумя диалогами"""
            response = await auth_client_user_1.get(TestDialogs.get_dialogs_url)
            data = HttpAssertions.assert_success_response(
                response=response, response_model=ChatResponse, is_list=True
            )
            assert len(data) == 2
            # Проверяем, что оба диалога есть
            dialog_ids = [d.id for d in data]
            assert created_dialog_user1_user2.id in dialog_ids
            assert created_dialog_user1_user3.id in dialog_ids

        @pytest.mark.asyncio
        async def test_get_dialogs_with_unread_messages(
            self,
            auth_client_user_2,
            created_not_read_message_statuses_in_dialog_1_2,
        ):
            """Тест: получение списка диалогов с непрочитанным сообщением"""
            response = await auth_client_user_2.get(TestDialogs.get_dialogs_url)
            data = HttpAssertions.assert_success_response(
                response=response, response_model=ChatResponse, is_list=True
            )

            assert len(data) == 1
            dialog = data[0]
            assert dialog.unread_count_message == 1
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

        @pytest.mark.asyncio
        async def test_get_dialogs_with_read_messages(
            self,
            auth_client_user_2,
            created_read_message_statuses_in_dialog_1_2,
        ):
            """Тест: получение списка диалогов с прочитанным сообщением"""
            from src.schemas import ChatResponse

            response = await auth_client_user_2.get(TestDialogs.get_dialogs_url)
            data = HttpAssertions.assert_success_response(
                response=response, response_model=ChatResponse, is_list=True
            )

            assert len(data) == 1
            dialog = data[0]
            assert dialog.unread_count_message == 0
            assert dialog.last_message is not None
            assert dialog.last_message.content == "Hello from user 1 to user 2!"

        @pytest.mark.asyncio
        async def test_get_dialogs_unauthorized_error(self, client):
            """Тест: получение диалогов без авторизации"""
            response = await client.get(TestDialogs.get_dialogs_url)

            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
            )

        @pytest.mark.asyncio
        async def test_get_dialogs_with_invalid_token(self, client):
            """Тест: получение диалогов с невалидным токеном"""
            client.headers["Authorization"] = "Bearer invalid_token"
            response = await client.get(TestDialogs.get_dialogs_url)

            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Невалидный токен",
            )

    class TestCreateDialog:
        """Тесты создания диалога"""

        @pytest.mark.asyncio
        async def test_create_dialog_success(
            self,
            auth_client_user_1,
            created_user_1,
            created_user_2,
            test_db,
        ):
            """Тест: успешное создание диалога между user_1 и user_2"""
            data = DialogDataFactory.create_dialog(created_user_2.id)

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data,
            )
            dialog_data = HttpAssertions.assert_success_response(
                response=response,
                response_model=DialogDetailResponse,
            )

            assert dialog_data.user1.username == created_user_1.username
            assert dialog_data.user2.username == created_user_2.username
            assert dialog_data.created_at is not None

            # Проверяем, что диалог в БД
            async for session in test_db.create_session():
                await DialogDatabaseAssertions.assert_dialog_exists(
                    session=session,
                    user1_id=created_user_1.id,
                    user2_id=created_user_2.id,
                )

        @pytest.mark.asyncio
        async def test_create_dialog_with_self(
            self,
            auth_client_user_1,
            created_user_1,
        ):
            """Тест: создание диалога с самим собой"""
            data = DialogDataFactory.create_dialog(created_user_1.id)

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Диалог с одним пользователем не может существовать",
                expected_status=400,
            )

        @pytest.mark.asyncio
        async def test_create_dialog_with_non_existent_user(
            self,
            auth_client_user_1,
        ):
            """Тест: создание диалога с несуществующим пользователем"""
            data = DialogDataFactory.create_dialog(uuid4())

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data,
            )
            HttpAssertions.assert_not_found_error(
                response=response,
                expected_message="Пользователь не найден",
            )

        @pytest.mark.asyncio
        async def test_create_dialog_already_exists(
            self,
            auth_client_user_1,
            created_user_2,
            created_dialog_user1_user2,
        ):
            """Тест: создание уже существующего диалога"""
            data = DialogDataFactory.create_dialog(created_user_2.id)
            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data,
            )

            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Диалог с таким пользователем уже существует",
                expected_status=409,
            )

        @pytest.mark.asyncio
        async def test_create_dialog_unauthorized(
            self,
            client,
            created_user_2,
        ):
            """Тест: создание диалога без авторизации"""
            data = DialogDataFactory.create_dialog(created_user_2.id)

            response = await client.post(
                TestDialogs.create_dialog_url,
                json=data,
            )
            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
            )

        @pytest.mark.asyncio
        async def test_create_dialog_invalid_token(
            self,
            client,
            created_user_2,
        ):
            """Тест: создание диалога с невалидным токеном"""
            client.headers["Authorization"] = "Bearer invalid_token"
            data = {
                "interlocutor": str(created_user_2.id),
            }

            response = await client.post(
                TestDialogs.create_dialog_url,
                json=data,
            )

            HttpAssertions.assert_unauthorized_error(
                response=response,
                expected_message="Невалидный токен",
            )

        @pytest.mark.asyncio
        async def test_create_dialog_missing_interlocutor(
            self,
            auth_client_user_1,
        ):
            """Тест: создание диалога без указания собеседника"""
            data = {}

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data,
            )

            HttpAssertions.assert_validation_error(response)

        @pytest.mark.asyncio
        async def test_create_dialog_wrong_interlocutor_type(
            self,
            auth_client_user_1,
        ):
            """Тест: создание диалога с неверным типом interlocutor"""
            data = DialogDataFactory.create_dialog("user_2")

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data,
            )

            HttpAssertions.assert_validation_error(
                response=response,
                expected_message="Невалидные данные  !!!",
            )

        @pytest.mark.asyncio
        async def test_create_dialog_reverse_order_already_exists(
            self,
            auth_client_user_1,
            auth_client_user_2,
            created_user_1,
            created_user_2,
            test_db,
        ):
            """
            Тест: создание диалога от второго пользователя к первому (обратный порядок)
            Ожидается: диалог создан (или найден существующий), проверка уникальности
            """
            # Сначала создаем диалог от user_1 к user_2
            data_1_2 = DialogDataFactory.create_dialog(created_user_2.id)

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=data_1_2,
            )
            # Проверяем, что диалог создался
            HttpAssertions.assert_success_response(
                response=response,
                response_model=DialogDetailResponse,
            )
            async for session in test_db.create_session():
                await DialogDatabaseAssertions.assert_dialog_exists(
                    session=session,
                    user1_id=created_user_1.id,
                    user2_id=created_user_2.id,
                )

            # Пытаемся создать диалог наоборот от user_2 к user_1
            data_2_1 = DialogDataFactory.create_dialog(created_user_1.id)
            response = await auth_client_user_2.post(
                TestDialogs.create_dialog_url,
                json=data_2_1,
            )
            HttpAssertions.assert_error_response(
                response=response,
                expected_message="Диалог с таким пользователем уже существует",
                expected_status=409,
            )

    class TestDeleteDialog:
        """Тесты удаления диалога (эндпоинт для разработчиков)"""

        @pytest.mark.asyncio
        @pytest.mark.parametrize("first_is_deleter", [True, False])
        async def test_interlocutor_deletes_dialog(
            self,
            first_is_deleter,
            auth_client_user_1,
            auth_client_user_2,
            created_multiple_messages_in_dialog_1_2,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: любой из собеседников удаляет диалог, удаляются диалог и все его сообщения"""
            client = auth_client_user_1 if first_is_deleter else auth_client_user_2
            dialog_id = created_dialog_user1_user2.id

            response = await client.delete(TestDialogs.delete_dialog_url(dialog_id))

            result = HttpAssertions.assert_success_response(
                response, DeleteDialogResponse
            )
            assert result.dialog_id == dialog_id
            assert result.deleted_messages == 3
            async for session in test_db.create_session():
                await DatabaseAssertions.assert_not_exists(session, Dialogs, id=dialog_id)
                await MessageDatabaseAssertions.assert_messages_count(
                    session, 0, dialog_id=dialog_id
                )
                for message in created_multiple_messages_in_dialog_1_2:
                    await MessageDatabaseAssertions.assert_message_not_exists(
                        session, message.id
                    )

        @pytest.mark.asyncio
        async def test_delete_empty_dialog(
            self, auth_client_user_1, created_dialog_user1_user2, test_db
        ):
            """Тест: диалог без сообщений удаляется, удалено 0 сообщений"""
            response = await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )

            result = HttpAssertions.assert_success_response(
                response, DeleteDialogResponse
            )
            assert result.deleted_messages == 0
            async for session in test_db.create_session():
                await DatabaseAssertions.assert_not_exists(
                    session, Dialogs, id=created_dialog_user1_user2.id
                )

        @pytest.mark.asyncio
        async def test_statuses_are_deleted(
            self,
            auth_client_user_1,
            created_not_read_message_statuses_in_dialog_1_2,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: статусы чтения сообщений диалога удаляются вместе с ним"""
            message = created_not_read_message_statuses_in_dialog_1_2

            await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )

            async for session in test_db.create_session():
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
            """Тест: все файлы диалога удаляются из хранилища"""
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
                TestDialogs.delete_dialog_url(chat_id)
            )

            result = HttpAssertions.assert_success_response(
                response, DeleteDialogResponse
            )
            assert result.deleted_messages == 2
            FilesAssertions.assert_chat_files_dir_not_exists(chat_id)

        @pytest.mark.asyncio
        async def test_other_dialogs_are_not_affected(
            self,
            auth_client_user_1,
            created_user_1,
            created_dialog_user1_user2,
            created_dialog_user1_user3,
            test_db,
        ):
            """Тест: другой диалог, его сообщения и файлы остаются нетронутыми"""
            other = created_dialog_user1_user3
            other_file = FileFactory.create_stored_file(
                f"user_files/chats/{other.id}/file/uuid_keep.txt"
            )
            await create_message(test_db, created_user_1, dialog=created_dialog_user1_user2)
            other_message = await create_message(
                test_db,
                created_user_1,
                dialog=other,
                content=None,
                message_type=MessageType.FILE,
                file_url=other_file,
            )

            await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )

            FilesAssertions.assert_file_exists_and_delete(other_file, other.id)
            async for session in test_db.create_session():
                await DatabaseAssertions.assert_exists(session, Dialogs, id=other.id)
                await MessageDatabaseAssertions.assert_messages_count(
                    session, 1, dialog_id=other.id
                )
                await DialogDatabaseAssertions.assert_last_message(
                    session, other.id, other_message.id
                )

        @pytest.mark.asyncio
        async def test_dialog_disappears_from_both_chat_lists(
            self,
            auth_client_user_1,
            auth_client_user_2,
            created_dialog_user1_user2,
        ):
            """Тест: после удаления диалога его нет в списках чатов обоих собеседников"""
            await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )

            for client in (auth_client_user_1, auth_client_user_2):
                response = await client.get(TestDialogs.get_dialogs_url)
                dialogs = HttpAssertions.assert_success_response(
                    response=response, response_model=ChatResponse, is_list=True
                )
                assert dialogs == []

        @pytest.mark.asyncio
        async def test_dialog_can_be_created_again(
            self,
            auth_client_user_1,
            created_user_2,
            created_message_in_dialog_1_2,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: после удаления тот же диалог можно создать заново (пустым)"""
            await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )

            response = await auth_client_user_1.post(
                TestDialogs.create_dialog_url,
                json=DialogDataFactory.create_dialog(created_user_2.id),
            )

            HttpAssertions.assert_success_response(
                response=response, response_model=DialogDetailResponse
            )
            response = await auth_client_user_1.get(TestDialogs.get_dialogs_url)
            dialogs = HttpAssertions.assert_success_response(
                response=response, response_model=ChatResponse, is_list=True
            )
            assert len(dialogs) == 1
            assert dialogs[0].last_message is None

        @pytest.mark.asyncio
        async def test_cannot_write_to_deleted_dialog(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
        ):
            """Тест: в удалённый диалог нельзя написать -> 404"""
            await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )
            data = MessagesDataFactory.create_message_data(
                chat_type=ChatType.DIALOGS, chat_id=str(created_dialog_user1_user2.id)
            )

            response = await auth_client_user_1.post(
                url_builder.messages("create", "dev"), data=data
            )

            HttpAssertions.assert_not_found_error(response, "Диалог не найден")

        @pytest.mark.asyncio
        async def test_not_an_interlocutor_cannot_delete(
            self,
            auth_client_user_3,
            created_multiple_messages_in_dialog_1_2,
            created_dialog_user1_user2,
            test_db,
        ):
            """Тест: посторонний не может удалить чужой диалог -> 403, диалог и сообщения остаются"""
            dialog_id = created_dialog_user1_user2.id

            response = await auth_client_user_3.delete(
                TestDialogs.delete_dialog_url(dialog_id)
            )

            HttpAssertions.assert_error_response(
                response, "Вы не являетесь участником данного диалога", 403
            )
            async for session in test_db.create_session():
                await DatabaseAssertions.assert_exists(session, Dialogs, id=dialog_id)
                await MessageDatabaseAssertions.assert_messages_count(
                    session, 3, dialog_id=dialog_id
                )

        @pytest.mark.asyncio
        async def test_delete_dialog_not_found(self, auth_client_user_1):
            """Тест: несуществующий диалог -> 404"""
            response = await auth_client_user_1.delete(
                TestDialogs.delete_dialog_url(uuid4())
            )

            HttpAssertions.assert_not_found_error(response, "Диалог не найден")

        @pytest.mark.asyncio
        async def test_delete_dialog_invalid_id(self, auth_client_user_1):
            """Тест: id диалога не UUID -> 422"""
            response = await auth_client_user_1.delete(
                url_builder.dialogs("not-a-uuid", "dev")
            )

            HttpAssertions.assert_validation_error(response)

        @pytest.mark.asyncio
        async def test_delete_dialog_unauthorized(
            self, client, created_dialog_user1_user2
        ):
            """Тест: без авторизации -> 401"""
            response = await client.delete(
                TestDialogs.delete_dialog_url(created_dialog_user1_user2.id)
            )

            HttpAssertions.assert_unauthorized_error(
                response, "Вы не авторизованы! Войдите пожалуйста в аккаунт"
            )
