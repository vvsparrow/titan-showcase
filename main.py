import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import config
from database import init_db
from webhook import start_web_server
from handlers.admin import admin_router
from handlers.client import client_router
from tasks import daily_billing_check, run_monthly_deduction
from handlers.support import support_router
from loader import dp

# Логирование
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main() -> None:
    # 1. ТОЛЬКО прокси (тот самый, который выдал 200 OK в твоем тесте)
    session = AiohttpSession(proxy="http://xray-proxy:1080")

    # 2. Инициализация бота
    bot = Bot(
        token=config.BOT_TOKEN.get_secret_value(),
        session=session,
        default=DefaultBotProperties(parse_mode="HTML"),
    )

    await init_db()
    await start_web_server(bot)

    # Регистрация роутеров
    dp.include_router(client_router)
    dp.include_router(admin_router)
    dp.include_router(support_router)

    # Планировщик для рассылки
    scheduler = AsyncIOScheduler(timezone="Asia/Novosibirsk")
    scheduler.add_job(
        run_monthly_deduction, "cron", day=19, hour=10, minute=0, args=[bot]
    )
    scheduler.add_job(daily_billing_check, "cron", hour=10, minute=0, args=[bot])
    scheduler.start()

    logger.info("Everything is ready. Starting Polling...")

    try:
        # Удаляем вебхук и очищаем очередь (чтобы кнопки сразу заработали)
        await bot.delete_webhook(drop_pending_updates=True)

        # Запуск опроса
        await dp.start_polling(bot)
    finally:
        if bot.session:
            await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")
    except Exception as e:
        logger.critical(f"Unexpected error: {e}")
