# WebSocket-протокол

Подключение: `ws://<host>/api/v1/websocket/connect?token=<access_token>`

## Формат кадров

Все кадры — JSON-объект с тремя полями: `type`, `request_id`, `data`. Формат **одинаков** в обе стороны; отличается только словарь значений `type`.

### Клиент → сервер (команда)

```json
{"type": "<WebSocketCommandType>", "request_id": "a1" | null, "data": { ... }}
```

- `type` — тип команды (`WebSocketCommandType`), см. таблицу ниже.
- `request_id` — необязателен (строка до 64 символов). Если передан, сервер вернёт его в `ack`/`error` отправителю с тем же значением.
- `data` — данные команды (набор полей зависит от `type`).

### Сервер → клиент (событие)

```json
{"type": "<WebSocketEventType>", "request_id": "a1" | null, "data": { ... }}
```

- `type` — тип события (`WebSocketEventType`):
    - `ack`, `error` как подтверждение отправителю
    - событие для остальных участников.
- `request_id`:
  - `ack` / `error` — `request_id` команды, на которую это ответ (если клиент его передавал; иначе `null`);
  - все события — всегда `null`.
- `data` — содержимое события (данные ответа на команду).

### Правила ответов

- Каждая команда получает **ровно один** `ack` или `error` — кроме `typing` (см. ниже).
- `error` возвращается, если команда не выполнена; `data` = `{"code": "<имя исключения>", "message": "<текст>"}`.
- Инициатор команды событие как таковое **не получает** — он получает `ack`/`error` с результатом. Остальные участники получают событие
- `typing` — частая команда: `ack` не шлётся (только `error`, если что-то не так). Событие `typing` рассылается остальным участникам чата.

## Команды (`WebSocketCommandType`, клиент → сервер)

| type | data | Права | data в ack |
|---|---|---|---|
| `ping` | — | любой | `{timestamp}` |
| `typing` | `{chat_id, chat_type, is_typing}` | участник чата | — (ack не шлётся) |
| `join_chat` | `{chat_id, chat_type}` | участник чата | `null` |
| `leave_chat` | — | любой | `null` |
| `message_create` | `{chat_id, chat_type, message_type, content?, sticker_id?, reply_message_id?, file_url?}` | участник чата | `{id, sender{username, avatar_url}, type, created_at, content, sticker{id, file_url, emoji}, file_url, reply_message{sender{...}, type, created_at, content, sticker{..}}, is_edited}` |
| `message_update` | `{id, content?, content_delete?, reply_message_id?, reply_message_delete?, sticker_id?, file_url?, file_delete?}` | автор сообщения | `{id, chat_id, changes{}}` — в `changes` только изменившиеся поля |
| `group_create` | `{title, description?, is_private, members[]}` | любой | `{id, title, avatar_url, is_private}` |
| `group_update` | `{group_id, title?, description?, is_private?, avatar_url?, avatar_delete?}` | админ группы | `{group_id, changes{}}` |
| `group_delete` | `{group_id}` | создатель | `{group_id, deleted_messages}` |
| `group_members_add` | `{group_id, members[]}` | админ группы | `{members[]}` — только новые (у каждого `username`, `avatar_url`) |
| `group_member_remove` | `{group_id, user_id}` | админ группы | `{group_id, user{username, avatar_url}}` |
| `group_member_role_update` | `{group_id, user_id, role}` | админ группы | `{group_id, user{username, role}}` |
| `group_join` | `{group_id}` | любой (публичная группа) | `{group_id, joined_at}` |
| `group_leave` | `{group_id}` | участник (не создатель) | `{group_id, leaved_at}` |
| `group_transfer_owner` | `{group_id, new_owner_id}` | создатель | `{group_id, old_owner_username, new_owner_username}` |

Файлы — только по HTTP. Т.е перед тем как создать сообщение с файлом или поставить аватарку, ее нужно загрузить по HTTP и потом в команде WS использовать полученные `avatar_url` или `file_url`.

## События (`WebSocketEventType`, сервер → клиент)

Помимо `ack`/`error` (ответы отправителю), сервер рассылает события участникам.

| type | data | Кому |
|---|---|---|
| `message_created` | `{id, sender{username, avatar_url}, type, created_at, content, sticker{id, file_url, emoji}, file_url, reply_message{sender{...}, type, created_at, content, sticker{..}}, is_edited}` | участникам чата |
| `message_updated` | `{id, chat_id, changes{}}` — в `changes` только изменившиеся поля | участникам чата |
| `system_message_created` | `{type, content, created_at}` | участникам группы |
| `typing` | `{chat_id, chat_type, is_typing, username, timestamp}` | участникам чата (кроме отправителя) |
| `group_created` | `{group{id, title, avatar_url, is_private}, created_by}` | добавленным участникам |
| `group_updated` | `{group_id, changes{}, updated_by}` — в `changes` только изменённые поля | всем участникам |
| `group_deleted` | `{group_id, deleted_by}` | всем бывшим участникам |
| `group_members_added` | `{group_id, members?[]{username, avatar_url}, added_by, group?{id, title, avatar_url, is_private}}` — `group` только новым участникам; `members` только старым участникам | всем участникам  |
| `group_member_removed` | `{group_id, user{username, avatar_url}, removed_by?}` | всем, включая исключённого |
| `group_member_role_updated` | `{group_id, user{username, avatar_url}, updated_by}` | всем участникам |
| `group_joined` | `{group_id, joined_username}` | всем участникам (о вступлении в публичную группу) |
| `group_leaved` | `{group_id, leaved_username}` | всем участникам (о самостоятельном выходе) |
| `group_owner_changed` | `{group_id, old_owner_username, new_owner_username}` | всем участникам |

## Примеры

### Обновление группы

```
-> {"type": "group_update", "request_id": "a1",
    "data": {"group_id": "…", "title": "Новое имя"}}

   (отправителю)
<- {"type": "ack", "request_id": "a1",
    "data": {"group_id": "…", "changes": {"title": "Новое имя"}}}

   (остальным участникам)
<- {"type": "group_updated", "request_id": null,
    "data": {"group_id": "…", "changes": {"title": "Новое имя"}, "updated_by": "tamiron_post"}}
```

### Вступление в публичную группу

```
-> {"type": "group_join", "request_id": "b2", "data": {"group_id": "…"}}

   (отправителю)
<- {"type": "ack", "request_id": "b2",
    "data": {"group_id": "…", "joined_at": "2025-01-01T12:00:00"}}

   (всем участникам, включая вступившего)
<- {"type": "group_joined", "request_id": null,
    "data": {"group_id": "…", "joined_username": "tamiron_post"}}

   (всем участникам)
<- {"type": "system_message_created", "request_id": null,
    "data": {"type": "system", "content": "tamiron_post присоединился(ась) к группе",
             "created_at": "2025-01-01T12:00:00"}}
```

### Ошибка

```
-> {"type": "group_update", "request_id": "a1",
    "data": {"group_id": "…", "title": ""}}

<- {"type": "error", "request_id": "a1",
    "data": {"code": "ValidationError", "message": "Название не может быть пустым"}}
```

### Ping

```
-> {"type": "ping"}

<- {"type": "ack", "request_id": null,
    "data": {"timestamp": "2025-01-01T12:00:00"}}
```

## Замечания

- `request_id` — строка до 64 символов, генерируется клиентом. Если клиент его не передал, `ack`/`error` придут с `request_id: null` — сопоставить ответ с командой можно только по порядку (не рекомендуется при параллельных командах).
- `data` в `ack` может быть `null`, если у команды нет полезного результата (join_chat, leave_chat).
- Ошибки типизированы полем `code` (стабильное имя исключения); `message` — для показа пользователю и может меняться.
- В событиях `group_*` поля `*_by` — это `username` инициатора. Для `group_joined`/`group_leaved` инициатор — сам участник, поэтому отдельного `*_by` нет.