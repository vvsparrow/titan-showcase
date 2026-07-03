import logging
import asyncio
from datetime import datetime
from typing import cast, Any, Dict
from aiogram import Bot
from aiogram.utils.keyboard import InlineKeyboardBuilder
import database
from config import config

# Настройка логгера для задач
logger = logging.getLogger(__name__)


async def daily_billing_check(bot: Bot) -> None:
    """Фоновая задача: проверка долгов и рассылки по расписанию (20-26 числа)"""
    today = datetime.now().day
    logger.info(f">>> Проверка биллинга. Сегодня {today}-е число.")

    # Получаем всех должников (у кого баланс < 0)
    debtors = await database.get_debtors()

    # Словари для подсчета уведомлений по каждому админу
    stats: Dict[int, int] = {config.ADMIN_ID: 0, config.PARTNER_ID: 0}

    for d in debtors:
        user = cast(Any, d)
        uid = int(user["tg_id"])
        owner_id = user["owner_id"]
        to_pay = abs(int(user["balance"]))

        try:
            # --- 20-25 ЧИСЛО: НАПОМИНАНИЕ ---
            if 20 <= today <= 25:
                text = (
                    "Здравствуйте.\n\n"
                    "Напоминаем, что оплата услуг технического обслуживания сетей связи "
                    "и систем безопасности за следующий месяц производится <b>до 25 числа</b> "
                    "(включительно) текущего месяца <b>до 20:00</b>\n\n"
                    f"👤 <i>Клиент ID:</i> <b>{user['client_id']}</b>\n"
                    f"📋 <i>Тариф:</i> <b>{user['tariff_price']} руб/мес</b>\n\n"
                    f"💳 <i>Сумма к оплате:</i> <b>{to_pay} руб.</b>\n\n"
                    "⚠ При отключении услуг за несвоевременную оплату, вам будет выставлен "
                    "счет в размере 200 рублей за <b>повторное подключение</b>."
                )
                builder = InlineKeyboardBuilder()
                # ИСПРАВЛЕНО: pay_sbp -> pay_debt
                builder.button(
                    text=f"🔗 Оплатить {to_pay} руб.", callback_data="pay_debt"
                )
                await bot.send_message(
                    uid, text, reply_markup=builder.as_markup(), parse_mode="HTML"
                )

                if owner_id in stats:
                    stats[owner_id] += 1
                await asyncio.sleep(0.5)

            # --- 26 ЧИСЛО: ОТКЛЮЧЕНИЕ + ШТРАФ ---
            elif today == 26:
                await database.apply_penalty(uid, 200)
                # Рассчитываем сумму с учетом только что наложенного штрафа
                to_pay_after_penalty = abs(int(user["balance"]) - 200)

                text = (
                    "⛔ <b>Услуги приостановлены</b>\n\n"
                    "К сожалению, оплата не поступила вовремя.\n"
                    "В итоговую сумму включена стоимость повторного подключения <b>200 руб.</b> \n\n"
                    f"👤 <i>Клиент ID:</i> <b>{user['client_id']}</b>\n"
                    f"💳 <i>Итого к оплате:</i> <b>{to_pay_after_penalty} руб.</b>"
                )
                builder = InlineKeyboardBuilder()
                # ИСПРАВЛЕНО: pay_sbp -> pay_debt
                builder.button(
                    text=f"🔗 Оплатить {to_pay_after_penalty} руб.",
                    callback_data="pay_debt",
                )
                await bot.send_message(
                    uid, text, reply_markup=builder.as_markup(), parse_mode="HTML"
                )

                if owner_id in stats:
                    stats[owner_id] += 1
                await asyncio.sleep(0.5)

        except Exception as e:
            logger.error(f"Ошибка рассылки для пользователя {uid}: {e}")

    # РАЗДЕЛЬНЫЕ ОТЧЕТЫ АДМИНАМ
    if 20 <= today <= 26:
        for adm_id, count in stats.items():
            try:
                report = (
                    f"📢 <b>Ваш отчет о рассылке ({today}-е число):</b>\n\n"
                    f"✅ Ваших клиентов уведомлено: <b>{count}</b>"
                )
                await bot.send_message(adm_id, report, parse_mode="HTML")
            except Exception:
                pass


async def run_monthly_deduction(bot: Bot) -> None:
    """Задача: списание абонентской платы и уведомление (19 число)"""
    logger.info(">>> Запуск ежемесячного списания АП.")
    processed_users = await database.perform_monthly_deduction()

    # Ключ - ID админа, значение - количество успешных уведомлений
    stats: Dict[int, int] = {config.ADMIN_ID: 0, config.PARTNER_ID: 0}

    for u in processed_users:
        user = cast(Any, u)
        owner_id = user["owner_id"]
        uid = int(user["tg_id"])

        try:
            text = (
                "💳 <b>Плановое списание АП</b>\n\n"
                f"Здравствуйте! По вашему ID <b>{user['client_id']}</b> произведено ежемесячное списание абонентской платы.\n\n"
                f"📋 <i>Сумма списания:</i> <b>{user['tariff_price']} руб.</b>\n"
                f"💰 <i>Текущий остаток:</i> <b>{user['balance']} руб.</b>"
            )
            builder = InlineKeyboardBuilder()

            if int(user["balance"]) < 0:
                to_pay = abs(int(user["balance"]))
                text += (
                    "\n\n⚠ <b>Внимание:</b> Для бесперебойной работы услуг и "
                    "во избежание отключения (срок оплаты до 25-го числа), "
                    "пожалуйста, пополните баланс."
                )
                # ИСПРАВЛЕНО: pay_sbp -> pay_debt
                builder.button(
                    text=f"🔗 Оплатить {to_pay} руб.", callback_data="pay_debt"
                )

            await bot.send_message(
                uid,
                text,
                parse_mode="HTML",
                reply_markup=builder.as_markup() if int(user["balance"]) < 0 else None,
            )

            if owner_id in stats:
                stats[owner_id] += 1
            await asyncio.sleep(0.5)

        except Exception as e:
            logger.error(f"Ошибка в уведомлении АП для {uid}: {e}")

    # РАЗДЕЛЬНЫЕ ОТЧЕТЫ АДМИНАМ
    for adm_id, count in stats.items():
        try:
            report = (
                f"💳 <b>Ваш отчет о списании (19-е число):</b>\n\n"
                f"✅ У ваших клиентов списана АП: <b>{count}</b> чел."
            )
            await bot.send_message(adm_id, report, parse_mode="HTML")
        except Exception:
            pass
