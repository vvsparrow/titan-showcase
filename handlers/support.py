import logging
from aiogram import Router, F, Bot, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters import StateFilter

import database
from config import config
from loader import dp  # Используем наш новый лоадер

support_router = Router()
logger = logging.getLogger(__name__)

ADMIN_ID = config.ADMIN_ID
PARTNER_ID = config.PARTNER_ID


class SupportStates(StatesGroup):
    on_support = State()
    admin_chatting = State()


def get_client_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Завершить диалог")]],
        resize_keyboard=True,
        is_persistent=True,
    )


def get_admin_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Выйти из чата")]],
        resize_keyboard=True,
        is_persistent=True,
    )


# --- ЛОГИКА КЛИЕНТА ---


@support_router.callback_query(F.data == "client_support_start")
async def cb_support_start(call: CallbackQuery, state: FSMContext):
    if not call.message or not isinstance(call.message, Message):
        return
    await state.set_state(SupportStates.on_support)
    await call.message.answer(
        "👨‍💻 <b>Связь со специалистом включена.</b>\nПишите ваши вопросы прямо сюда.",
        reply_markup=get_client_kb(),
    )
    await call.answer()


@support_router.message(StateFilter(SupportStates.on_support))
async def process_support_msg(message: Message, state: FSMContext, bot: Bot):
    if not message.text or not message.from_user:
        return

    if message.text.startswith("/"):
        return

    user = await database.get_user_info(message.from_user.id)
    cid = user["client_id"] if user else 0
    target_admin = PARTNER_ID if cid >= 4000 else ADMIN_ID

    if message.text == "❌ Завершить диалог":
        await state.clear()
        await message.answer(
            "✅ <b>Диалог завершен.</b>", reply_markup=ReplyKeyboardRemove()
        )
        await bot.send_message(
            target_admin, f"⏹ <b>Клиент ID {cid} завершил диалог.</b>"
        )
        return

    # Проверка состояния админа
    admin_state_ctx = dp.fsm.get_context(bot, target_admin, target_admin)
    admin_state = await admin_state_ctx.get_state()
    admin_data = await admin_state_ctx.get_data()

    is_already_chatting = (
        admin_state == SupportStates.admin_chatting
        and admin_data.get("reply_to") == message.from_user.id
    )

    alert_text = f"📩 <b>ID {cid if cid > 0 else '?'}:</b>\n{message.text}"

    if is_already_chatting:
        await bot.send_message(target_admin, alert_text)
    else:
        builder = InlineKeyboardBuilder()
        builder.button(
            text="✍ Ответить", callback_data=f"sup_reply_{message.from_user.id}"
        )
        builder.button(
            text="✅ Закрыть", callback_data=f"sup_close_{message.from_user.id}"
        )
        builder.adjust(1)
        await bot.send_message(
            target_admin, alert_text, reply_markup=builder.as_markup()
        )


# --- ЛОГИКА АДМИНА ---


@support_router.callback_query(F.data.startswith("sup_reply_"))
async def cb_admin_reply_start(call: CallbackQuery, state: FSMContext):
    if not call.data or not call.message or not isinstance(call.message, Message):
        return

    target_id = int(call.data.split("_")[2])
    await state.update_data(reply_to=target_id)
    await state.set_state(SupportStates.admin_chatting)

    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(
        "✉ <b>Чат открыт.</b>\nТеперь всё, что вы напишете, уйдет клиенту.",
        reply_markup=get_admin_kb(),
    )
    await call.answer()


@support_router.message(StateFilter(SupportStates.admin_chatting))
async def process_admin_chat(message: Message, state: FSMContext, bot: Bot):
    if not message.text or message.text.startswith("/"):
        return

    if message.text == "❌ Выйти из чата":
        data = await state.get_data()
        target_id = data.get("reply_to")

        # Уведомляем клиента перед тем как очистить состояние
        if target_id:
            try:
                await bot.send_message(
                    int(target_id),
                    "⏹ <b>Специалист завершил диалог.</b>",
                    reply_markup=ReplyKeyboardRemove(),
                )
            except Exception:
                pass

        await state.clear()
        await message.answer(
            "✅ <b>Вы вышли из режима чата.</b>", reply_markup=ReplyKeyboardRemove()
        )
        return

    data = await state.get_data()
    target_id = data.get("reply_to")
    try:
        await bot.send_message(
            int(target_id), f"👨‍💻 <b>Специалист:</b>\n\n{message.text}"
        )
    except Exception:
        await message.answer("❌ Ошибка отправки.")


@support_router.callback_query(F.data.startswith("sup_close_"))
async def cb_admin_close(call: CallbackQuery, bot: Bot):
    if not call.data or not call.message or not isinstance(call.message, Message):
        return

    target_id = int(call.data.split("_")[2])
    try:
        await bot.send_message(
            target_id,
            "✅ <b>Специалист закрыл вопрос.</b>",
            reply_markup=ReplyKeyboardRemove(),
        )
        await call.message.edit_text(
            f"{call.message.text}\n\n✅ <b>Закрыто админом.</b>"
        )
    except Exception:
        pass
    await call.answer()
