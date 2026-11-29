import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand

from .config import load_config
from .db import Database
from .handlers import business, user


async def cleanup_loop(db: Database, days: int) -> None:
    while True:
        removed = await db.cleanup(days)
        if removed:
            logging.info("Удалено старых сообщений: %d", removed)
        await asyncio.sleep(3600)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = load_config()
    db = Database(config.db_path)
    await db.connect()

    bot = Bot(config.bot_token)
    dp = Dispatcher(db=db, config=config)
    dp.include_routers(business.router, user.router)

    await bot.set_my_commands([
        BotCommand(command="start", description="Запуск и статус"),
        BotCommand(command="settings", description="Настройки уведомлений"),
        BotCommand(command="help", description="Как подключить"),
    ])

    tasks = [asyncio.create_task(cleanup_loop(db, config.retention_days))]
    # RUN_SECONDS: корректно остановиться через N секунд (для GitHub Actions)
    run_seconds = int(os.getenv("RUN_SECONDS", "0"))
    if run_seconds > 0:
        async def stop_later() -> None:
            await asyncio.sleep(run_seconds)
            logging.info("RUN_SECONDS истекло, останавливаюсь")
            await dp.stop_polling()
        tasks.append(asyncio.create_task(stop_later()))
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        for t in tasks:
            t.cancel()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
