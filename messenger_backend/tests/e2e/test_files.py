import pytest
from uuid import uuid4

from src.core.config import get_settings
from src.schemas import AvatarURLResponse, FileURLResponse
from src.schemas.enums import ChatType, MessageType
from tests.helpers.assertions import (
    HttpAssertions,
    FilesAssertions,
    GroupDatabaseAssertions,
)
from tests.helpers import url_builder


class TestFiles:
    """Тесты для работы с файлами"""

    # URLs
    upload_file_url = url_builder.files("messages", "upload_file")
    download_file_url = url_builder.files("messages", "download_file")

    @staticmethod
    def upload_avatar_url(group_id):
        """Загрузка файла аватарки (группа не меняется)"""
        return url_builder.files("groups", str(group_id), "avatar", "upload")

    @staticmethod
    def dev_avatar_url(group_id):
        """Загрузка и сразу установка аватарки (для разработчиков)"""
        return url_builder.files("groups", str(group_id), "avatar", "dev")

    class TestUploadFile:
        """Тесты загрузки файла"""

        class TestDialog:
            """Тесты для диалогов"""

            @pytest.mark.asyncio
            async def test_upload_file_in_dialog_success(
                self, auth_client_user_1, created_dialog_user1_user3, test_text_file
            ):
                """Тест: успешная загрузка файла в диалог"""
                chat_id = created_dialog_user1_user3.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                result = HttpAssertions.assert_success_response(
                    response, FileURLResponse
                ).model_dump()
                assert result["file_url"]

                # Проверяем, что файл сохранен и удаляем его
                FilesAssertions.assert_file_exists_and_delete(
                    file_path=result["file_url"], chat_id=chat_id
                )

            @pytest.mark.asyncio
            async def test_upload_image_in_dialog_success(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_image_file,
            ):
                """Тест: загрузка изображения в диалог"""
                chat_id = created_dialog_user1_user2.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.IMAGE,
                }

                with open(test_image_file, "rb") as f:
                    files = {"upload_file": ("test.jpg", f, "image/jpeg")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                result = HttpAssertions.assert_success_response(
                    response, FileURLResponse
                ).model_dump()
                assert result["file_url"]

                # Проверяем, что файл сохранен и удаляем его
                FilesAssertions.assert_file_exists_and_delete(
                    file_path=result["file_url"], chat_id=chat_id
                )

            @pytest.mark.asyncio
            async def test_upload_voice_in_dialog_success(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_audio_file,
            ):
                """Тест: загрузка аудио в диалог"""
                chat_id = created_dialog_user1_user2.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.VOICE,
                }

                with open(test_audio_file, "rb") as f:
                    files = {"upload_file": ("test.mp3", f, "audio/mpeg")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                result = HttpAssertions.assert_success_response(
                    response, FileURLResponse
                ).model_dump()
                assert result["file_url"]

                # Проверяем, что файл сохранен и удаляем его
                FilesAssertions.assert_file_exists_and_delete(
                    file_path=result["file_url"], chat_id=chat_id
                )

            @pytest.mark.asyncio
            async def test_upload_file_in_dialog_not_member(
                self,
                auth_client_user_2,
                created_dialog_user1_user3,
                test_text_file,
            ):
                """Тест: загрузка файла в диалог, где пользователь не участник"""
                chat_id = created_dialog_user1_user3.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_2.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником данного диалога",
                    expected_status=403,
                )

        class TestGroup:
            """Тесты для групп"""

            @pytest.mark.asyncio
            async def test_upload_file_in_group_success(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_text_file,
            ):
                """Тест: успешная загрузка текстового файла в группу"""
                chat_id = created_group_user1_user2_user3.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                result = HttpAssertions.assert_success_response(
                    response, FileURLResponse
                ).model_dump()
                assert result["file_url"]

                # Проверяем, что файл сохранен и удаляем его
                FilesAssertions.assert_file_exists_and_delete(
                    file_path=result["file_url"], chat_id=chat_id
                )

            @pytest.mark.asyncio
            async def test_upload_file_in_group_not_member(
                self,
                auth_client_user_2,
                created_group_user1_user3,
                test_text_file,
            ):
                """Тест: загрузка файла в группу, где пользователь не участник"""
                chat_id = created_group_user1_user3.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_2.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником группы",
                    expected_status=403,
                )

        class TestCommon:
            """Общие тесты для всех чатов"""

            @pytest.mark.asyncio
            async def test_upload_file_wrong_chat_type(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_text_file,
            ):
                """Тест: загрузка файла с неверным типом чата"""
                chat_id = created_dialog_user1_user2.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Группа не найдена",
                )

            @pytest.mark.asyncio
            async def test_upload_file_wrong_file_type_for_message(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
                test_text_file,
            ):
                """Тест: загрузка файла с типом IMAGE, но с txt файлом"""
                chat_id = created_dialog_user1_user2.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.IMAGE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Для типа сообщения image, не подходит тип файла text/plain",
                    expected_status=415,
                )

            @pytest.mark.asyncio
            async def test_upload_file_unauthorized(
                self,
                client,
                created_dialog_user1_user2,
                test_text_file,
            ):
                """Тест: загрузка файла без авторизации"""
                chat_id = created_dialog_user1_user2.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await client.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
                )

            @pytest.mark.asyncio
            async def test_upload_file_invalid_token(
                self,
                client,
                created_dialog_user1_user2,
                test_text_file,
            ):
                """Тест: загрузка файла с невалидным токеном"""
                client.headers["Authorization"] = "Bearer invalid_token"
                chat_id = created_dialog_user1_user2.id

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await client.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Невалидный токен",
                )

            @pytest.mark.asyncio
            async def test_upload_file_non_existent_chat(
                self,
                auth_client_user_1,
                test_text_file,
            ):
                """Тест: загрузка файла в несуществующий чат"""
                chat_id = uuid4()

                data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=data,
                        files=files,
                    )

                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Диалог не найден",
                )

    class TestDownloadFile:
        """Тесты скачивания файла"""

        class TestDialog:
            """Тесты для диалогов"""

            @pytest.mark.asyncio
            async def test_download_in_dialog_success(
                self,
                auth_client_user_1,
                created_dialog_user1_user3,
                test_text_file,
            ):
                """Тест: успешное скачивание файла из диалога"""
                # загружаем файл
                chat_id = created_dialog_user1_user3.id
                upload_data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    upload_response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=upload_data,
                        files=files,
                    )

                upload_result = upload_response.json()
                file_url = upload_result["file_url"]

                # Скачиваем файл
                download_data = {
                    "file_path": file_url,
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                }

                response = await auth_client_user_1.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )

                assert response.status_code == 200
                assert "Content-Disposition" in response.headers
                assert (
                    response.headers["Content-Disposition"]
                    == 'attachment; filename="test.txt"'
                )
                assert "text/plain" in response.headers["content-type"]
                assert response.content == b"Test file content for message"

                FilesAssertions.assert_file_exists_and_delete(
                    file_path=file_url, chat_id=chat_id
                )

            @pytest.mark.asyncio
            async def test_download_file_not_dialog_member(
                self,
                auth_client_user_1,
                created_dialog_user1_user3,
                auth_client_user_2,
                test_text_file,
            ):
                """Тест: скачивание файла не участником диалога"""
                # Загружаем файл от user_1
                chat_id = created_dialog_user1_user3.id
                upload_data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    upload_response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=upload_data,
                        files=files,
                    )

                upload_result = upload_response.json()
                file_url = upload_result["file_url"]

                # Пытается скачать user_2 (не участник)
                download_data = {
                    "file_path": file_url,
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                }

                response = await auth_client_user_2.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником данного диалога",
                    expected_status=403,
                )

                # Очищаем
                FilesAssertions.assert_file_exists_and_delete(
                    file_path=file_url, chat_id=chat_id
                )

        class TestGroup:
            """Тесты для групп"""

            @pytest.mark.asyncio
            async def test_download_in_group_success(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_text_file,
            ):
                """Тест: успешное скачивание файла из диалога"""
                # загружаем файл
                chat_id = created_group_user1_user2_user3.id
                upload_data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    upload_response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=upload_data,
                        files=files,
                    )

                upload_result = upload_response.json()
                file_url = upload_result["file_url"]

                # Скачиваем файл
                download_data = {
                    "file_path": file_url,
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                }

                response = await auth_client_user_1.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )

                assert response.status_code == 200
                assert "Content-Disposition" in response.headers
                assert (
                    response.headers["Content-Disposition"]
                    == 'attachment; filename="test.txt"'
                )
                assert "text/plain" in response.headers["content-type"]
                assert response.content == b"Test file content for message"

                FilesAssertions.assert_file_exists_and_delete(
                    file_path=file_url, chat_id=chat_id
                )

            @pytest.mark.asyncio
            async def test_download_file_not_group_member(
                self,
                auth_client_user_1,
                auth_client_user_2,
                created_group_user1_user3,
                test_text_file,
            ):
                """Тест: скачивание файла не участником группы"""
                # Загружаем файл от user_1
                chat_id = created_group_user1_user3.id
                upload_data = {
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                    "file_type": MessageType.FILE,
                }

                with open(test_text_file, "rb") as f:
                    files = {"upload_file": ("test.txt", f, "text/plain")}
                    upload_response = await auth_client_user_1.post(
                        TestFiles.upload_file_url,
                        data=upload_data,
                        files=files,
                    )
                upload_result = upload_response.json()
                file_url = upload_result["file_url"]

                # Пытается скачать user_2 (не участник)
                download_data = {
                    "file_path": file_url,
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.GROUP,
                }

                response = await auth_client_user_2.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )

                HttpAssertions.assert_error_response(
                    response=response,
                    expected_message="Вы не являетесь участником группы",
                    expected_status=403,
                )
                # Очищаем
                FilesAssertions.assert_file_exists_and_delete(file_url, chat_id)

        class TestCommon:
            """Общие тесты для всех чатов"""

            @pytest.mark.asyncio
            async def test_download_non_existent_file(
                self,
                auth_client_user_1,
                created_dialog_user1_user2,
            ):
                """Тест: скачивание несуществующего файла"""
                chat_id = created_dialog_user1_user2.id
                file_url = f"user_files/chats/{chat_id}/file/non_existent.txt"

                download_data = {
                    "file_path": file_url,
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                }

                response = await auth_client_user_1.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )

                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Файл не найден",
                )

            @pytest.mark.asyncio
            async def test_download_file_unauthorized(
                self,
                client,
                created_dialog_user1_user2,
            ):
                """Тест: скачивание файла без авторизации"""
                chat_id = created_dialog_user1_user2.id
                download_data = {
                    "file_path": "chats/file.txt",
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                }

                response = await client.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )

                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Вы не авторизованы! Войдите пожалуйста в аккаунт",
                )

            @pytest.mark.asyncio
            async def test_download_file_invalid_token(
                self,
                client,
                created_dialog_user1_user2,
            ):
                """Тест: скачивание файла с невалидным токеном"""
                client.headers["Authorization"] = "Bearer invalid_token"
                chat_id = created_dialog_user1_user2.id

                download_data = {
                    "file_path": "chats/file.txt",
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                }
                response = await client.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )
                HttpAssertions.assert_unauthorized_error(
                    response=response,
                    expected_message="Невалидный токен",
                )

            @pytest.mark.asyncio
            async def test_download_file_non_existent_chat(self, auth_client_user_1):
                """Тест: скачивание файла из несуществующего чата"""
                chat_id = uuid4()

                download_data = {
                    "file_path": "chats/file.txt",
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                }
                response = await auth_client_user_1.post(
                    TestFiles.download_file_url,
                    json=download_data,
                )
                HttpAssertions.assert_not_found_error(
                    response=response,
                    expected_message="Диалог не найден",
                )

    class TestDownloadFileAccess:
        """Файл можно скачать только из чата, в папке которого он лежит"""

        @staticmethod
        async def _upload(client, chat_id, chat_type, test_text_file) -> str:
            with open(test_text_file, "rb") as f:
                response = await client.post(
                    TestFiles.upload_file_url,
                    data={
                        "chat_id": str(chat_id),
                        "chat_type": chat_type,
                        "file_type": MessageType.FILE,
                    },
                    files={"upload_file": ("test.txt", f, "text/plain")},
                )
            return response.json()["file_url"]

        @pytest.mark.asyncio
        async def test_download_file_of_another_chat_fail(
            self,
            auth_client_user_1,
            created_dialog_user1_user2,
            created_dialog_user1_user3,
            test_text_file,
        ):
            """Тест: файл из одного чата нельзя скачать, назвав другой чат (где ты участник)"""
            file_url = await self._upload(
                auth_client_user_1,
                created_dialog_user1_user3.id,
                ChatType.DIALOGS,
                test_text_file,
            )

            response = await auth_client_user_1.post(
                TestFiles.download_file_url,
                json={
                    "file_path": file_url,
                    "chat_id": str(created_dialog_user1_user2.id),
                    "chat_type": ChatType.DIALOGS,
                },
            )

            HttpAssertions.assert_error_response(
                response, "Файл не относится к этому чату", 400
            )
            FilesAssertions.assert_file_exists_and_delete(
                file_path=file_url, chat_id=created_dialog_user1_user3.id
            )

        @pytest.mark.asyncio
        @pytest.mark.parametrize(
            "template",
            [
                "user_files/chats/{chat_id}/../../../.env",  # выход через ..
                "/etc/passwd",  # абсолютный путь
                "user_files/chats/{chat_id}/../{other}/file/x.txt",  # в обход папки
            ],
        )
        async def test_download_path_traversal_fail(
            self, auth_client_user_1, created_dialog_user1_user2, template
        ):
            """Тест: пути с '..' и абсолютные пути отклоняются"""
            chat_id = created_dialog_user1_user2.id
            file_path = template.format(chat_id=chat_id, other=uuid4())

            response = await auth_client_user_1.post(
                TestFiles.download_file_url,
                json={
                    "file_path": file_path,
                    "chat_id": str(chat_id),
                    "chat_type": ChatType.DIALOGS,
                },
            )

            HttpAssertions.assert_error_response(
                response, "Файл не относится к этому чату", 400
            )

    class TestGroupAvatar:
        """Работа с аватарками групп"""

        class TestUploadAvatar:
            """Загрузка файла аватарки (группа не меняется: привязка через group_update)"""

            @pytest.mark.asyncio
            async def test_upload_avatar_success(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_image_file,
                test_db,
            ):
                """Тест: админ загружает файл, получает avatar_url, у группы аватарки нет"""
                group_id = created_group_user1_user2_user3.id

                with open(test_image_file, "rb") as f:
                    response = await auth_client_user_1.post(
                        TestFiles.upload_avatar_url(group_id),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                result = HttpAssertions.assert_success_response(
                    response, AvatarURLResponse
                )
                assert result.avatar_url.startswith("avatars")
                assert f"{group_id}_avatar.jpg" in result.avatar_url

                async for session in test_db.create_session():
                    await GroupDatabaseAssertions.assert_group_avatar_url(
                        session=session, group_id=group_id, expected_url=None
                    )
                # Проверяем, что аватарка сохранена и удаляем ее
                FilesAssertions.assert_group_avatar_exists_and_delete(file_path=result.avatar_url, group_id=group_id)
                

            @pytest.mark.asyncio
            async def test_upload_avatar_not_image_fail(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_text_file,
            ):
                """Тест: не изображение -> 415"""
                with open(test_text_file, "rb") as f:
                    response = await auth_client_user_1.post(
                        TestFiles.upload_avatar_url(created_group_user1_user2_user3.id),
                        files={"avatar": ("avatar.txt", f, "text/plain")},
                    )

                HttpAssertions.assert_error_response(
                    response,
                    "Аватар должен быть изображением, получен: text/plain",
                    415,
                )

            @pytest.mark.asyncio
            async def test_upload_avatar_too_large_fail(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_large_image_file,
            ):
                """Тест: файл больше допустимого размера -> 413"""
                max_size = get_settings().files.avatar_max_size_mb

                with open(test_large_image_file, "rb") as f:
                    response = await auth_client_user_1.post(
                        TestFiles.upload_avatar_url(created_group_user1_user2_user3.id),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                HttpAssertions.assert_error_response(
                    response,
                    f"Размер файла не должен превышать {max_size} МБ",
                    413,
                )

            @pytest.mark.asyncio
            async def test_upload_avatar_not_admin_fail(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
                test_image_file,
            ):
                """Тест: не админ -> 403"""
                with open(test_image_file, "rb") as f:
                    response = await auth_client_user_2.post(
                        TestFiles.upload_avatar_url(created_group_user1_user2_user3.id),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                HttpAssertions.assert_error_response(
                    response,
                    "Только администратор группы может выполнять это действие",
                    403,
                )

            @pytest.mark.asyncio
            async def test_upload_avatar_group_not_found(
                self, auth_client_user_1, test_image_file
            ):
                """Тест: несуществующая группа -> 404"""
                with open(test_image_file, "rb") as f:
                    response = await auth_client_user_1.post(
                        TestFiles.upload_avatar_url(uuid4()),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                HttpAssertions.assert_not_found_error(response, "Группа не найдена")

            @pytest.mark.asyncio
            async def test_upload_avatar_unauthorized(
                self, client, created_group_user1_user2_user3, test_image_file
            ):
                """Тест: без авторизации -> 401"""
                with open(test_image_file, "rb") as f:
                    response = await client.post(
                        TestFiles.upload_avatar_url(created_group_user1_user2_user3.id),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                HttpAssertions.assert_unauthorized_error(
                    response,
                    "Вы не авторизованы! Войдите пожалуйста в аккаунт",
                )

        class TestUploadAndSetAvatarDev:
            """Загрузка и сразу установка аватарки (эндпоинт для разработчиков)"""

            @pytest.mark.asyncio
            async def test_set_avatar_success(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_image_file,
                test_db,
            ):
                """Тест: файл сохраняется и становится аватаркой группы"""
                group_id = created_group_user1_user2_user3.id

                with open(test_image_file, "rb") as f:
                    response = await auth_client_user_1.put(
                        TestFiles.dev_avatar_url(group_id),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                result = HttpAssertions.assert_success_response(
                    response, AvatarURLResponse
                )
                async for session in test_db.create_session():
                    await GroupDatabaseAssertions.assert_group_avatar_url(
                        session=session,
                        group_id=group_id,
                        expected_url=result.avatar_url,
                    )
                # Проверяем, что аватарка сохранена и удаляем ее
                FilesAssertions.assert_group_avatar_exists_and_delete(file_path=result.avatar_url, group_id=group_id)

            @pytest.mark.asyncio
            async def test_replace_avatar_deletes_old_file(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_image_file,
            ):
                """Тест: при замене аватарки с другим именем старый файл удаляется"""
                group_id = created_group_user1_user2_user3.id
                urls = []
                for filename in ("first.jpg", "second.jpg"):
                    with open(test_image_file, "rb") as f:
                        response = await auth_client_user_1.put(
                            TestFiles.dev_avatar_url(group_id),
                            files={"avatar": (filename, f, "image/jpeg")},
                        )
                    urls.append(
                        HttpAssertions.assert_success_response(
                            response, AvatarURLResponse
                        ).avatar_url
                    )

                FilesAssertions.assert_file_not_exists(urls[0])
                FilesAssertions.assert_group_avatar_exists_and_delete(file_path=urls[1], group_id=group_id)

            @pytest.mark.asyncio
            async def test_set_avatar_not_image_fail(
                self,
                auth_client_user_1,
                created_group_user1_user2_user3,
                test_text_file,
            ):
                """Тест: не изображение -> 415"""
                with open(test_text_file, "rb") as f:
                    response = await auth_client_user_1.put(
                        TestFiles.dev_avatar_url(created_group_user1_user2_user3.id),
                        files={"avatar": ("avatar.txt", f, "text/plain")},
                    )

                HttpAssertions.assert_error_response(
                    response,
                    "Аватар должен быть изображением, получен: text/plain",
                    415,
                )

            @pytest.mark.asyncio
            async def test_set_avatar_not_admin_fail(
                self,
                auth_client_user_2,
                created_group_user1_user2_user3,
                test_image_file,
            ):
                """Тест: не админ -> 403"""
                with open(test_image_file, "rb") as f:
                    response = await auth_client_user_2.put(
                        TestFiles.dev_avatar_url(created_group_user1_user2_user3.id),
                        files={"avatar": ("avatar.jpg", f, "image/jpeg")},
                    )

                HttpAssertions.assert_error_response(
                    response,
                    "Только администратор группы может выполнять это действие",
                    403,
                )
