"""Все тексты бота в одном месте. Формат — HTML."""
import html
from datetime import datetime

DESCRIPTION = (
    "Показывает сообщения, которые собеседник удалил или изменил, "
    "и сохраняет фото, видео и голосовые с таймером.\n\n"
    "Работает через Telegram Business — нужен Premium."
)
SHORT_DESCRIPTION = "Удалённые и изменённые сообщения — в одном месте."


def home(connected: bool) -> str:
    if connected:
        return (
            "<b>DeleteKing</b>\n\n"
            "Всё работает. Если собеседник удалит или изменит сообщение, "
            "оно появится здесь."
        )
    return (
        "<b>DeleteKing</b>\n\n"
        "Сохраняю то, что от вас пытаются скрыть: удалённые сообщения, "
        "правки, фото и голосовые с таймером.\n\n"
        "Бот пока не подключён — это займёт полминуты."
    )


def howto(username: str) -> str:
    return (
        "<b>Подключение</b>\n\n"
        "1. Настройки → Telegram Business\n"
        f"2. Чат-боты → <code>@{username}</code>\n"
        "3. Выберите, к каким чатам дать доступ\n\n"
        "<i>Нужен Telegram Premium. Бот видит только сообщения, "
        "пришедшие после подключения.</i>"
    )


ABOUT = (
    "<b>Как это работает</b>\n\n"
    "<b>Удалённые.</b> Пришлю текст или файл, который собеседник удалил.\n\n"
    "<b>Изменённые.</b> Покажу, как сообщение выглядело до правки.\n\n"
    "<b>С таймером.</b> Такие фото, видео, голосовые и кружки не доходят "
    "до ботов сами. Ответьте на сообщение любым текстом — и я сохраню его сюда.\n\n"
    "<i>Ваши собственные сообщения не отслеживаются.</i>"
)

SETTINGS = "<b>Уведомления</b>\n\nО чём сообщать:"

CONNECTED = (
    "<b>Бот подключён</b>\n\n"
    "Удалённые и изменённые сообщения будут приходить сюда."
)
DISCONNECTED = (
    "<b>Бот отключён</b>\n\n"
    "Чтобы подключить снова: Настройки → Telegram Business → Чат-боты."
)
TIMED_FAILED = "Не получилось сохранить — возможно, сообщение уже исчезло."


# --- уведомления ---

def esc(s: str | None) -> str:
    return html.escape(s or "")


def who(name: str | None, user_id: int | None) -> str:
    name = esc(name) or "Собеседник"
    return f'<a href="tg://user?id={user_id}">{name}</a>' if user_id else name


def when(ts: int) -> str:
    dt = datetime.fromtimestamp(ts)
    if dt.date() == datetime.now().date():
        return dt.strftime("%H:%M")
    return dt.strftime("%d.%m, %H:%M")


def quote(text: str | None, media_label: str | None = None, strike: bool = False) -> str:
    parts = []
    if media_label:
        parts.append(f"<i>[{media_label}]</i>")
    if text:
        body = esc(text)
        parts.append(f"<s>{body}</s>" if strike else body)
    inner = " ".join(parts) or "<i>пусто</i>"
    tag = "blockquote expandable" if text and len(text) > 300 else "blockquote"
    return f"<{tag}>{inner}</blockquote>"


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def deleted(sender: str, body: str, sent_at: int) -> str:
    return f"<b>Удалено</b> · {sender}\n{body}<i>отправлено {when(sent_at)}</i>"


def deleted_bulk_header(sender: str, n: int) -> str:
    word = plural(n, "сообщение", "сообщения", "сообщений")
    return f"<b>Удалено {n} {word}</b> · {sender}"


def edited(sender: str, old: str, new: str) -> str:
    return f"<b>Изменено</b> · {sender}\n{old}{new}"
