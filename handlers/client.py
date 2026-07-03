import logging
from typing import cast, Any, Optional

from aiogram import Router, F, Bot
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# ГЛУБОКИЕ ИМПОРТЫ (решают проблему Pyright)
from aiogram.types.message import Message
from aiogram.types.callback_query import CallbackQuery
from aiogram.types.inline_keyboard_markup import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

import database
from config import config
from payments import get_sbp_payload

logger = logging.getLogger(__name__)
client_router = Router()


class ClientData(StatesGroup):
    waiting_for_email = State()
    confirm_email = State()
    waiting_for_topup_amount = State()


ADMIN_LIST = [config.ADMIN_ID, config.PARTNER_ID]

# --- ЛОГИКА UI ---


async def get_profile_ui(user_id: int) -> tuple[str, Optional[InlineKeyboardMarkup]]:
    raw_user = await database.get_user_info(user_id)
    user = cast(Any, raw_user)

    if user_id in ADMIN_LIST and not user:
        builder = InlineKeyboardBuilder()
        builder.button(text="🛠 Панель управления", callback_data="admin_main")
        return "👑 Добро пожаловать в панель управления, Админ!", builder.as_markup()

    if user:
        tariff, balance = user["tariff_price"], user["balance"]
        text = (
            f"👤 Клиент ID: <b>{user['client_id']}</b>\n"
            f"📋 Тариф: <b>{tariff} руб/мес</b>\n"
            f"💰 Баланс: <b>{balance} руб</b>\n"
            f"⚙ Статус: <b>{user['status']}</b>\n"
            f"📄 <a href='https://ipsvn-pay.ru'>Юридическая информация</a>"
        )
        builder = InlineKeyboardBuilder()
        builder.button(text="📜 История платежей", callback_data="client_history")
        builder.button(text="💰 Пополнить баланс", callback_data="client_topup_start")
        builder.button(text="👨💻 Поддержка", callback_data="client_support_start")

        if user_id in ADMIN_LIST:
            builder.button(text="🛠 Панель управления", callback_data="admin_main")
        if balance < 0:
            builder.button(
                text=f"🔗 Оплатить долг {abs(balance)} руб.", callback_data="pay_debt"
            )

        builder.adjust(1)
        return text, builder.as_markup()

    return "", None


# --- ХЕНДЛЕРЫ ---


@client_router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext, bot: Bot):
    if not message.from_user:
        return
    await state.clear()
    user_id = message.from_user.id
    text, kb = await get_profile_ui(user_id)

    if kb:
        await message.answer(text, reply_markup=kb, disable_web_page_preview=True)
    else:
        await message.answer("🔒 Доступ ограничен. Заявка отправлена администратору.")
        kb_adm = InlineKeyboardBuilder()
        kb_adm.button(text="✅ Одобрить", callback_data=f"approve_{user_id}")
        admin_text = f"🔔 <b>НОВАЯ ЗАЯВКА</b>\n\n👤 Имя: <b>{message.from_user.full_name}</b>\n🆔 ID: <code>{user_id}</code>"
        for admin_id in ADMIN_LIST:
            try:
                await bot.send_message(
                    admin_id, admin_text, reply_markup=kb_adm.as_markup()
                )
            except Exception as e:
                logger.error(f"Admin notify error: {e}")


@client_router.callback_query(F.data == "client_profile_back")
async def cb_back_to_profile(call: CallbackQuery, state: FSMContext):
    if not call.from_user or not isinstance(call.message, Message):
        return
    await state.clear()
    text, kb = await get_profile_ui(call.from_user.id)
    if kb:
        await call.message.edit_text(
            text, reply_markup=kb, disable_web_page_preview=True
        )
    await call.answer()


@client_router.callback_query(F.data == "client_topup_start")
async def cb_topup_start(call: CallbackQuery, state: FSMContext):
    if isinstance(call.message, Message):
        await state.set_state(ClientData.waiting_for_topup_amount)
        builder = InlineKeyboardBuilder()
        builder.button(text="↩ Отмена", callback_data="client_profile_back")
        await call.message.edit_text(
            "💰 Введите сумму пополнения (целое число):",
            reply_markup=builder.as_markup(),
        )
    await call.answer()


@client_router.message(StateFilter(ClientData.waiting_for_topup_amount))
async def process_topup_amount(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit() or not message.from_user:
        await message.answer("❌ Введите сумму числом:")
        return
    amount = int(message.text)
    if amount < 10:
        await message.answer("❌ Минимум 10 руб.")
        return
    user = cast(Any, await database.get_user_info(message.from_user.id))
    if not user.get("email"):
        await state.update_data(temp_amount=amount)
        await state.set_state(ClientData.waiting_for_email)
        await message.answer("📧 Введите ваш Email для чека:")
    else:
        await execute_payment(message, user, amount)
        await state.clear()


@client_router.callback_query(F.data == "pay_debt")
async def cb_pay_debt(call: CallbackQuery, state: FSMContext):
    if not call.from_user or not isinstance(call.message, Message):
        return
    user = cast(Any, await database.get_user_info(call.from_user.id))
    if not user.get("email"):
        await state.set_state(ClientData.waiting_for_email)
        await call.message.answer("📧 Введите ваш Email для чека:")
    else:
        await execute_payment(call.message, user, abs(int(user["balance"])))
    await call.answer()


@client_router.message(StateFilter(ClientData.waiting_for_email))
async def process_email(message: Message, state: FSMContext):
    if not message.text or "@" not in message.text or not message.from_user:
        await message.answer("❌ Некорректный Email:")
        return
    email = message.text.lower().strip()
    await database.update_user_email(message.from_user.id, email)
    data = await state.get_data()
    user = cast(Any, await database.get_user_info(message.from_user.id))
    amount = data.get("temp_amount") or abs(int(user["balance"]))
    await execute_payment(message, user, int(amount))
    await state.clear()


async def execute_payment(message: Message, user: Any, amount: int):
    status_msg = await message.answer(f"⏳ Формирование счета на {amount} руб...")
    url, error = await get_sbp_payload(
        int(user["tg_id"]), amount, user["email"], int(user["client_id"])
    )
    if url:
        builder = InlineKeyboardBuilder()
        builder.button(text="💳 Оплатить", url=url)
        builder.button(text="↩ Назад", callback_data="client_profile_back")
        await status_msg.edit_text(
            f"✅ Счёт на <b>{amount} руб.</b> готов!", reply_markup=builder.as_markup()
        )
    else:
        await status_msg.edit_text(f"❌ Ошибка: {error}")


@client_router.callback_query(F.data == "client_history")
async def cb_history(call: CallbackQuery):
    if not call.from_user or not isinstance(call.message, Message):
        return
    history = await database.get_payment_history(call.from_user.id, limit=12)
    if not history:
        await call.answer("Платежей нет.", show_alert=True)
        return
    text = "📜 <b>История платежей:</b>\n\n"
    for p in history:
        ph = cast(Any, p)
        text += (
            f"✅ <b>{ph['amount']} руб.</b> — {ph['created_at'].strftime('%d.%m.%Y')}\n"
        )
    builder = InlineKeyboardBuilder()
    builder.button(text="↩ Назад", callback_data="client_profile_back")
    await call.message.edit_text(text, reply_markup=builder.as_markup())
    await call.answer()
