"""Обработка Telegram Business: подключение, новые/изменённые/удалённые сообщения."""
import html
import logging
import time

from aiogram import Bot, Router
from aiogram.types import BusinessConnection, BusinessMessagesDeleted, Message

from ..db import Database, StoredMessage
from ..media import MEDIA_LABELS, TIMED_TYPES, extract_media, send_media

router = Router(name="business")
log = logging.getLogger(__name__)


def _name(m: Message) -> str:
    u = m.from_user
    if not u:
        return m.chat.full_name or "Собеседник"
    return u.full_name + (f" (@{u.username})" if u.username else "")


def _who(stored_name: str | None, from_id: int | None) -> str:
    name = html.escape(stored_name or "Собеседник")
    return f'<a href="tg://user?id={from_id}">{name}</a>' if from_id else name


def _body(text: str | None, media_type: str | None) -> str:
    parts = []
    if media_type:
        parts.append(MEDIA_LABELS.get(media_type, media_type))
    if text:
        parts.append(f"<blockquote>{html.escape(text)}</blockquote>")
    return "\n".join(parts) or "<i>(пустое сообщение)</i>"


@router.business_connection()
async def on_connection(bc: BusinessConnection, bot: Bot, db: Database) -> None:
    await db.upsert_connection(bc.id, bc.user.id, bc.is_enabled)
    text = (
        "✅ <b>Бот подключён!</b>\nТеперь я буду сообщать об удалённых и изменённых "
        "сообщениях собеседников и сохранять исчезающие медиа."
        if bc.is_enabled
        else "❌ <b>Бот отключён</b> от вашего аккаунта. Подключить снова: "
        "Настройки → Telegram Business → Чат-боты."
    )
    try:
        await bot.send_message(bc.user_chat_id, text, parse_mode="HTML")
    except Exception as e:  # пользователь мог не запускать бота
        log.warning("Не удалось уведомить %s: %s", bc.user.id, e)


@router.business_message()
async def on_business_message(message: Message, bot: Bot, db: Database) -> None:
    conn_id = message.business_connection_id
    owner_id = await db.get_connection_owner(conn_id)
    if owner_id is None:
        return

    # Сообщение от самого владельца: проверяем ответ на исчезающее медиа
    if message.from_user and message.from_user.id == owner_id:
        await _maybe_save_timed(message, bot, db, owner_id)
        return

    media_type, file_id = extract_media(message)
    await db.save_message(StoredMessage(
        connection_id=conn_id,
        chat_id=message.chat.id,
        message_id=message.message_id,
        from_id=message.from_user.id if message.from_user else None,
        from_name=_name(message),
        text=message.text or message.caption,
        media_type=media_type,
        file_id=file_id,
        created_at=int(time.time()),
    ))


async def _maybe_save_timed(message: Message, bot: Bot, db: Database, owner_id: int) -> None:
    """Исчезающие (одноразовые / с таймером) медиа не приходят боту напрямую.
    Если владелец ответит на такое сообщение, Telegram пришлёт его содержимое
    в reply_to_message — тогда скачиваем и сохраняем."""
    reply = message.reply_to_message
    if not reply or (reply.from_user and reply.from_user.id == owner_id):
        return
    media_type, file_id = extract_media(reply)
    if media_type not in TIMED_TYPES:
        return
    # Обычное медиа уже есть в кэше — значит, оно не исчезающее
    if await db.get_message(message.business_connection_id, reply.chat.id, reply.message_id):
        return
    settings = await db.get_settings(owner_id)
    if not settings.save_timed:
        return
    caption = f"🔥 <b>Исчезающее медиа</b> от {_who(_name(reply), reply.from_user and reply.from_user.id)}"
    try:
        await send_media(bot, owner_id, media_type, file_id, caption, download=True)
    except Exception as e:
        log.exception("Не удалось сохранить исчезающее медиа: %s", e)
        await bot.send_message(owner_id, "⚠️ Не удалось сохранить исчезающее медиа.")


@router.edited_business_message()
async def on_edited(message: Message, bot: Bot, db: Database) -> None:
    conn_id = message.business_connection_id
    owner_id = await db.get_connection_owner(conn_id)
    if owner_id is None or (message.from_user and message.from_user.id == owner_id):
        return

    old = await db.get_message(conn_id, message.chat.id, message.message_id)
    new_text = message.text or message.caption
    media_type, file_id = extract_media(message)

    settings = await db.get_settings(owner_id)
    if settings.notify_edits and old and (old.text != new_text or old.file_id != file_id):
        text = (
            f"✏️ {_who(old.from_name, old.from_id)} <b>изменил(а) сообщение</b>\n\n"
            f"<b>Было:</b>\n{_body(old.text, old.media_type)}\n\n"
            f"<b>Стало:</b>\n{_body(new_text, media_type)}"
        )
        await bot.send_message(owner_id, text[:4096], parse_mode="HTML")
        # если заменили медиа — пришлём старое
        if old.file_id and old.file_id != file_id:
            try:
                await send_media(bot, owner_id, old.media_type, old.file_id, "⬆️ Старое медиа")
            except Exception as e:
                log.warning("Не удалось отправить старое медиа: %s", e)

    await db.save_message(StoredMessage(
        connection_id=conn_id,
        chat_id=message.chat.id,
        message_id=message.message_id,
        from_id=message.from_user.id if message.from_user else None,
        from_name=_name(message),
        text=new_text,
        media_type=media_type,
        file_id=file_id,
        created_at=old.created_at if old else int(time.time()),
    ))


@router.deleted_business_messages()
async def on_deleted(event: BusinessMessagesDeleted, bot: Bot, db: Database) -> None:
    owner_id = await db.get_connection_owner(event.business_connection_id)
    if owner_id is None:
        return
    settings = await db.get_settings(owner_id)

    for mid in event.message_ids:
        old = await db.get_message(event.business_connection_id, event.chat.id, mid)
        if not old:
            continue
        await db.delete_message(event.business_connection_id, event.chat.id, mid)
        if not settings.notify_deletes:
            continue
        header = f"🗑 {_who(old.from_name, old.from_id)} <b>удалил(а) сообщение</b>"
        if old.file_id:
            caption = header + (f"\n\n<blockquote>{html.escape(old.text)}</blockquote>" if old.text else "")
            try:
                await send_media(bot, owner_id, old.media_type, old.file_id, caption)
                continue
            except Exception as e:
                log.warning("Не удалось переслать удалённое медиа: %s", e)
        await bot.send_message(
            owner_id, f"{header}\n\n{_body(old.text, old.media_type)}"[:4096], parse_mode="HTML"
        )
