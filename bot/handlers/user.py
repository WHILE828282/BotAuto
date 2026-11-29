"""Команды в личке с ботом: /start, /help, /settings, /stats."""
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from ..config import Config
from ..db import Database, UserSettings

router = Router(name="user")
router.message.filter(F.chat.type == "private")

HOWTO = (
    "<b>Как подключить:</b>\n"
    "1. Откройте <b>Настройки → Telegram Business</b> (нужен Telegram Premium)\n"
    "2. Выберите <b>Чат-боты</b>\n"
    "3. Введите юзернейм этого бота и выберите, к каким чатам дать доступ\n"
    "4. Готово — я пришлю подтверждение\n\n"
    "<b>Что я умею:</b>\n"
    "🗑 Показываю сообщения, которые собеседник удалил\n"
    "✏️ Показываю, что было до редактирования\n"
    "🔥 Сохраняю исчезающие фото/видео/голосовые/кружки — "
    "просто <b>ответьте</b> на такое сообщение любым текстом\n\n"
    "⚠️ Сохраняются только сообщения, пришедшие <i>после</i> подключения бота."
)


def settings_kb(s: UserSettings) -> InlineKeyboardMarkup:
    def btn(label: str, on: bool, field: str) -> list[InlineKeyboardButton]:
        return [InlineKeyboardButton(text=f"{'✅' if on else '❌'} {label}", callback_data=f"t:{field}")]

    return InlineKeyboardMarkup(inline_keyboard=[
        btn("Удалённые сообщения", s.notify_deletes, "notify_deletes"),
        btn("Изменённые сообщения", s.notify_edits, "notify_edits"),
        btn("Исчезающие медиа", s.save_timed, "save_timed"),
    ])


@router.message(CommandStart())
async def cmd_start(message: Message, db: Database) -> None:
    await db.ensure_user(message.from_user.id)
    status = (
        "🟢 Бот подключён к вашему аккаунту."
        if await db.is_connected(message.from_user.id)
        else "🔴 Бот ещё не подключён."
    )
    await message.answer(
        f"👋 Привет, {message.from_user.first_name}!\n\n{status}\n\n{HOWTO}\n\n"
        "Настройки уведомлений: /settings",
        parse_mode="HTML",
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HOWTO, parse_mode="HTML")


@router.message(Command("settings"))
async def cmd_settings(message: Message, db: Database) -> None:
    s = await db.get_settings(message.from_user.id)
    await message.answer("⚙️ <b>Настройки уведомлений</b>", parse_mode="HTML", reply_markup=settings_kb(s))


@router.callback_query(F.data.startswith("t:"))
async def cb_toggle(cb: CallbackQuery, db: Database) -> None:
    await db.toggle_setting(cb.from_user.id, cb.data[2:])
    s = await db.get_settings(cb.from_user.id)
    await cb.message.edit_reply_markup(reply_markup=settings_kb(s))
    await cb.answer("Сохранено")


@router.message(Command("stats"))
async def cmd_stats(message: Message, db: Database, config: Config) -> None:
    if message.from_user.id not in config.admin_ids:
        return
    st = await db.stats()
    await message.answer(
        f"📊 Пользователей: {st['users']}\n"
        f"🔗 Подключено: {st['connected']}\n"
        f"💾 Сообщений в кэше: {st['messages']}"
    )
