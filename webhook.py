import logging
import hashlib
from typing import cast

from aiohttp import web
from aiogram import Bot

import database
from config import config

# Настройка логов
logger = logging.getLogger(__name__)


async def handle_paykeeper_webhook(request: web.Request) -> web.Response:
    """Обработка уведомлений от PayKeeper."""
    try:
        # Получаем данные
        data = await request.post()
        logger.info(f"Получено уведомление от PayKeeper: {dict(data)}")

        # Извлекаем поля и принудительно приводим к строкам для линтера
        pk_id = str(data.get("id", ""))
        pay_sum = str(data.get("sum", ""))
        client_id = str(data.get("clientid", ""))
        order_id_str = str(data.get("orderid", ""))
        pk_key = str(data.get("key", ""))

        if not all([pk_id, pay_sum, order_id_str, pk_key]):
            logger.error("В уведомлении PayKeeper отсутствуют обязательные поля")
            return web.Response(text="OK")

        # 1. Проверка подписи
        secret = config.PAYKEEPER_SECRET_KEY.get_secret_value()
        hash_str = f"{pk_id}{pay_sum}{client_id}{order_id_str}{secret}"
        my_key = hashlib.md5(hash_str.encode()).hexdigest()

        if my_key != pk_key:
            logger.warning(f"Ошибка подписи! Ожидалось {my_key}, пришло {pk_key}")
            return web.Response(text="ERR_SIGN")

        # 2. Подтверждаем платеж
        # Теперь order_id_str гарантированно строка, int() не будет ругаться
        payment_id = int(order_id_str)
        payment_record = await database.confirm_payment_record(payment_id)

        if payment_record:
            uid = int(payment_record["user_tg_id"])
            bot = cast(Bot, request.app["bot"])

            # --- УВЕДОМЛЕНИЕ КЛИЕНТА (ОБНОВЛЕННЫЙ ТЕКСТ) ---
            receipt_text = (
                "✅ <b>Оплата принята!</b>\n\n"
                "Ваш баланс успешно пополнен.\n"
                "--------------------------\n"
                f"💰 <b>Сумма:</b> {pay_sum} руб.\n"
                f"🧾 <b>Заказ №:</b> {payment_id}\n"
                "--------------------------\n"
                "Спасибо!"
            )

            try:
                await bot.send_message(uid, receipt_text)
                logger.info(f"Уведомление об оплате отправлено пользователю {uid}")
            except Exception as e:
                logger.error(f"Не удалось отправить сообщение пользователю {uid}: {e}")

        response_hash = hashlib.md5(f"{pk_id}{secret}".encode()).hexdigest()
        return web.Response(text=f"OK {response_hash}")

    except Exception as e:
        logger.error(f"Ошибка в обработчике вебхука PayKeeper: {e}")
        return web.Response(text="ERROR")


async def start_web_server(bot: Bot) -> None:
    """Запуск сервера для приема вебхуков."""
    app = web.Application()
    app["bot"] = bot
    # Меняем путь на более понятный
    app.router.add_post("/webhook/paykeeper", handle_paykeeper_webhook)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8000)
    await site.start()
    logger.info("🌍 PayKeeper Webhook server started on port 8000")
