import asyncio
import logging
from io import BytesIO
from datetime import datetime
from typing import cast, Any

from aiogram import Router, types, F, Bot
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, BufferedInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder

from openpyxl import Workbook
from openpyxl.styles import Font

from config import config
import database

admin_router = Router()
logger = logging.getLogger(__name__)

ADMIN_LIST = [config.ADMIN_ID, config.PARTNER_ID]


class AdminEdit(StatesGroup):
    waiting_for_id = State()
    waiting_for_name = State()  # Новое состояние для имени
    waiting_for_tariff = State()
    waiting_for_delete_id = State()
    waiting_for_direct_msg_id = State()
    waiting_for_direct_msg_text = State()
    waiting_for_broadcast_msg = State()
    waiting_for_balance_id = State()
    waiting_for_balance_amount = State()
    waiting_for_card_id = State()
    waiting_for_address = State()
    waiting_for_phone = State()
    waiting_for_comment = State()
    waiting_for_manual_pay_id = State()
    waiting_for_manual_pay_amount = State()


# --- ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ КАРТОЧКИ ---
async def send_client_card(
    event: Message | CallbackQuery, client: Any, state: FSMContext
):
    c = cast(Any, client)

    card_text = (
        f"👤 <b>Карточка клиента №{c['client_id']}</b>\n"
        f"--------------------------\n"
        f"👤 <b>Имя:</b> {c['name'] or 'не указано'}\n"  # Выводим имя
        f"💰 <b>Баланс:</b> {c['balance']} руб.\n"
        f"📋 <b>Тариф:</b> {c['tariff_price']} руб/мес\n"
        f"⚙ <b>Статус:</b> {c['status']}\n"
        f"📞 <b>Телефон:</b> {c['phone'] or 'не указан'}\n"
        f"📧 <b>Email:</b> {c['email'] or 'не указан'}\n"
        f"🏠 <b>Адрес:</b> {c['address'] or 'не указан'}\n"
        f"📝 <b>Заметка:</b> {c['comment'] or 'пусто'}\n"
        f"--------------------------\n"
        f"🆔 <code>TG:{c['tg_id']}</code>"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="👤 Имя", callback_data="edit_name")  # Кнопка имени
    builder.button(text="🏠 Адрес", callback_data="edit_address")
    builder.button(text="📞 Телефон", callback_data="edit_phone")
    builder.button(text="📝 Заметка", callback_data="edit_comment")
    builder.button(text="💰 Тариф", callback_data=f"set_tariff_{c['tg_id']}")
    builder.button(text="↩ В меню", callback_data="admin_main")
    builder.adjust(2, 2, 1, 1)  # Сетка кнопок: 2 в ряд, 2 в ряд, 1, 1

    await state.update_data(target_tg_id=c["tg_id"], target_client_id=c["client_id"])

    if isinstance(event, Message):
        await event.answer(card_text, reply_markup=builder.as_markup())
    elif (
        isinstance(event, CallbackQuery)
        and event.message
        and isinstance(event.message, types.Message)
    ):
        await event.message.answer(card_text, reply_markup=builder.as_markup())


# --- ГЛАВНОЕ МЕНЮ ---
@admin_router.message(Command("admin"))
@admin_router.callback_query(F.data == "admin_main")
async def admin_menu(event: types.Message | types.CallbackQuery, state: FSMContext):
    await state.clear()
    if not event.from_user or event.from_user.id not in ADMIN_LIST:
        return

    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data="admin_stats")
    builder.button(text="👥 Список клиентов", callback_data="admin_clients_list")
    builder.button(text="🔍 Карточка клиента", callback_data="admin_find_card")
    builder.button(text="💵 Внести платеж (Нал)", callback_data="admin_manual_pay")
    builder.button(text="💰 Изменить баланс", callback_data="admin_change_balance")
    builder.button(text="📥 Скачать базу (Excel)", callback_data="admin_export_excel")
    builder.button(text="✉ Написать клиенту", callback_data="admin_direct_msg")
    builder.button(text="📢 Рассылка всем", callback_data="admin_broadcast")
    builder.button(text="❌ Удалить клиента", callback_data="admin_delete_start")
    builder.adjust(2)

    text = "🛠 <b>Панель управления TITAN v3.2:</b>"

    if isinstance(event, types.Message):
        await event.answer(text, reply_markup=builder.as_markup())
    elif (
        isinstance(event, types.CallbackQuery)
        and event.message
        and isinstance(event.message, types.Message)
    ):
        await event.message.edit_text(text, reply_markup=builder.as_markup())
        await event.answer()


# --- СПИСОК КЛИЕНТОВ ---
@admin_router.callback_query(F.data == "admin_clients_list")
async def cb_clients_list(call: CallbackQuery):
    if not call.from_user:
        return
    users = await database.get_all_users(call.from_user.id)
    if not users:
        await call.answer("У вас пока нет клиентов.", show_alert=True)
        return

    text = "👥 <b>Ваши клиенты:</b>\n\n"
    for u in users:
        status_icon = "🟢" if u["status"] == "active" else "🔴"
        text += f"{status_icon} ID: <b>{u['client_id']}</b> | {u['balance']} руб.\n"

    builder = InlineKeyboardBuilder()
    builder.button(text="↩ Назад", callback_data="admin_main")

    if call.message and isinstance(call.message, types.Message):
        await call.message.edit_text(text, reply_markup=builder.as_markup())
    await call.answer()


# --- ОДОБРЕНИЕ ---
@admin_router.callback_query(F.data.startswith("approve_"))
async def admin_approve_user(callback: CallbackQuery, bot: Bot, state: FSMContext):
    if (
        not callback.from_user
        or callback.from_user.id not in ADMIN_LIST
        or not callback.data
    ):
        return

    try:
        new_user_id = int(callback.data.split("_")[1])
        existing_user = await database.get_user_info(new_user_id)

        if existing_user:
            await callback.answer("⚠ Уже одобрено!", show_alert=True)
            return

        await database.register_user(new_user_id, owner_id=callback.from_user.id)
        await state.clear()

        builder = InlineKeyboardBuilder()
        builder.button(
            text="🆔 Присвоить ID клиента", callback_data=f"set_client_id_{new_user_id}"
        )
        builder.button(
            text="💰 Установить Тариф", callback_data=f"set_tariff_{new_user_id}"
        )
        builder.adjust(1)

        if callback.message and isinstance(callback.message, types.Message):
            await callback.message.edit_text(
                f"✅ Пользователь <b>{new_user_id}</b> добавлен.\n\n⚠ <b>Настройте профиль:</b>",
                reply_markup=builder.as_markup(),
            )
        await bot.send_message(new_user_id, "🎉 Регистрация одобрена! Нажмите /start")

    except Exception as e:
        logger.error(f"Approve error: {e}")
        await callback.answer("Ошибка базы данных.")


# --- СТАТИСТИКА ---
@admin_router.callback_query(F.data == "admin_stats")
async def cb_admin_stats(call: CallbackQuery):
    if not call.from_user:
        return
    stats = await database.get_bot_stats(call.from_user.id)
    text = (
        f"📊 <b>Ваша статистика:</b>\n"
        f"--------------------------\n"
        f"👥 Всего клиентов: <b>{stats['total']}</b>\n"
        f"🟢 Активных: <b>{stats['active']}</b>\n"
        f"🔴 Отключенных: <b>{stats['inactive']}</b>\n\n"
        f"💰 Выручка в месяц: <b>{stats['money']} руб</b>\n"
        f"⚠ Должников: <b>{len(stats['debtors'])}</b>\n"
    )

    if stats["debtors"]:
        text += "\n<b>Список долгов:</b>\n"
        for d in stats["debtors"]:
            text += f"- ID {d['client_id']}: {d['balance']} руб.\n"

    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Обновить", callback_data="admin_stats")
    builder.button(text="↩ В меню", callback_data="admin_main")
    builder.adjust(1)

    if call.message and isinstance(call.message, types.Message):
        await call.message.edit_text(text, reply_markup=builder.as_markup())
    await call.answer()


# --- ВНЕСЕНИЕ ПЛАТЕЖА (РУЧНОЕ) ---
@admin_router.callback_query(F.data == "admin_manual_pay")
async def cb_manual_pay_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminEdit.waiting_for_manual_pay_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("💵 Введите <b>ID клиента</b> для внесения оплаты:")
    await call.answer()


@admin_router.message(AdminEdit.waiting_for_manual_pay_id)
async def process_manual_pay_id(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit() or not message.from_user:
        return
    client = await database.get_user_by_client_id(int(message.text))
    if not client or (
        client["owner_id"] != message.from_user.id
        and message.from_user.id != config.ADMIN_ID
    ):
        await message.answer("❌ Ошибка доступа.")
        await state.clear()
        return

    await state.update_data(
        target_tg_id=client["tg_id"], target_client_id=client["client_id"]
    )
    await state.set_state(AdminEdit.waiting_for_manual_pay_amount)
    await message.answer(f"💰 Введите <b>сумму</b> для клиента <b>{message.text}</b>:")


@admin_router.message(AdminEdit.waiting_for_manual_pay_amount)
async def process_manual_pay_amount(message: Message, state: FSMContext, bot: Bot):
    if not message.text or not message.text.replace("-", "").isdigit():
        return
    amount = int(message.text)
    data = await state.get_data()

    try:
        await database.add_manual_payment(data["target_tg_id"], amount)
        user = await database.get_user_info(data["target_tg_id"])
        if user:
            await message.answer(
                f"✅ Проведено! Новый баланс: <b>{user['balance']} руб.</b>"
            )
            await bot.send_message(
                data["target_tg_id"],
                f"🔔 <b>Уведомление о балансе</b>\n\nСумма: <b>{amount} руб.</b>\nБаланс: <b>{user['balance']} руб.</b>",
            )
    except Exception as e:
        logger.error(f"Manual pay fail: {e}")
        await message.answer("❌ Ошибка при проведении.")

    await state.clear()


# --- КАРТОЧКА КЛИЕНТА (ПОИСК) ---
@admin_router.callback_query(F.data == "admin_find_card")
async def cb_find_card_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminEdit.waiting_for_card_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("🔍 Введите <b>ID клиента</b> для поиска:")
    await call.answer()


@admin_router.message(AdminEdit.waiting_for_card_id)
async def process_card_search(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit() or not message.from_user:
        return
    client = await database.get_user_by_client_id(int(message.text))
    if not client or (
        client["owner_id"] != message.from_user.id
        and message.from_user.id != config.ADMIN_ID
    ):
        await message.answer("❌ Не найден.")
        await state.clear()
        return
    await send_client_card(message, client, state)


# --- РЕДАКТИРОВАНИЕ ПОЛЕЙ КАРТОЧКИ ---
@admin_router.callback_query(F.data.startswith("edit_"))
async def cb_edit_card_fields(call: CallbackQuery, state: FSMContext):
    if not call.data:
        return
    field = call.data.split("_")[1]

    # Динамически переключаем состояние
    state_to_set = getattr(AdminEdit, f"waiting_for_{field}", None)
    if state_to_set:
        await state.set_state(state_to_set)

    field_names = {
        "name": "Имя",
        "address": "Адрес",
        "phone": "Телефон",
        "comment": "Заметка",
    }

    if call.message and isinstance(call.message, types.Message):
        await call.message.answer(
            f"⌨ Введите данные для поля <b>{field_names.get(field, field)}</b>:"
        )
    await call.answer()


@admin_router.message(
    StateFilter(
        AdminEdit.waiting_for_name,
        AdminEdit.waiting_for_address,
        AdminEdit.waiting_for_phone,
        AdminEdit.waiting_for_comment,
    )
)
async def process_field_update(message: Message, state: FSMContext):
    if not message.text:
        return
    data = await state.get_data()
    tg_id = data["target_tg_id"]
    curr = await state.get_state()

    # Логика сохранения в зависимости от состояния
    if curr == AdminEdit.waiting_for_name.state:
        await database.update_user_name(tg_id, name=message.text)
    elif curr == AdminEdit.waiting_for_address.state:
        await database.update_user_details(tg_id, address=message.text)
    elif curr == AdminEdit.waiting_for_phone.state:
        await database.update_user_details(tg_id, phone=message.text)
    elif curr == AdminEdit.waiting_for_comment.state:
        await database.update_user_details(tg_id, comment=message.text)

    await message.answer("✅ Сохранено!")
    updated = await database.get_user_info(tg_id)
    if updated:
        await send_client_card(message, updated, state)


# --- ЭКСПОРТ EXCEL ---
@admin_router.callback_query(F.data == "admin_export_excel")
async def cb_export_excel(call: CallbackQuery):
    if not call.from_user:
        return
    await call.answer("⏳ Формирую Excel...")

    users = await database.get_all_users(call.from_user.id)
    wb = Workbook()

    ws = wb.active
    if ws is None:
        ws = wb.create_sheet()

    ws.append(
        [
            "ID",
            "Имя",
            "TG_ID",
            "Баланс",
            "Тариф",
            "Статус",
            "Email",
            "Телефон",
            "Адрес",
            "Заметка",
        ]
    )
    for u in users:
        user = cast(Any, u)
        ws.append(
            [
                user["client_id"],
                user["name"],
                user["tg_id"],
                user["balance"],
                user["tariff_price"],
                user["status"],
                user["email"],
                user["phone"],
                user["address"],
                user["comment"],
            ]
        )

    excel_file = BytesIO()
    wb.save(excel_file)
    excel_file.seek(0)
    filename = f"Base_{datetime.now().strftime('%d_%m')}.xlsx"
    file = BufferedInputFile(excel_file.read(), filename=filename)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer_document(file, caption="📂 Выгрузка базы клиентов")


# --- ЛИЧНЫЕ СООБЩЕНИЯ (ДИРЕКТ) ---
@admin_router.callback_query(F.data == "admin_direct_msg")
async def cb_direct_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminEdit.waiting_for_direct_msg_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("✉ Введите <b>ID клиента</b> для сообщения:")


@admin_router.message(AdminEdit.waiting_for_direct_msg_id)
async def process_msg_id(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit() or not message.from_user:
        return
    client = await database.get_user_by_client_id(int(message.text))
    if not client or (
        client["owner_id"] != message.from_user.id
        and message.from_user.id != config.ADMIN_ID
    ):
        await message.answer("❌ Ошибка доступа.")
        await state.clear()
        return

    await state.update_data(target_tg_id=client["tg_id"], target_client_id=message.text)
    await state.set_state(AdminEdit.waiting_for_direct_msg_text)
    await message.answer(f"📝 Текст для <b>{message.text}</b>:")


@admin_router.message(AdminEdit.waiting_for_direct_msg_text)
async def process_msg_text(message: Message, state: FSMContext, bot: Bot):
    if not message.text:
        return
    data = await state.get_data()
    try:
        await bot.send_message(
            data["target_tg_id"], f"📩 <b>Поддержка:</b>\n\n{message.text}"
        )
        await message.answer("✅ Отправлено!")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
    await state.clear()


# --- МАССОВАЯ РАССЫЛКА ---
@admin_router.callback_query(F.data == "admin_broadcast")
async def cb_broadcast_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminEdit.waiting_for_broadcast_msg)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("📢 Текст рассылки:")


@admin_router.message(AdminEdit.waiting_for_broadcast_msg)
async def process_broadcast(message: Message, state: FSMContext, bot: Bot):
    if not message.text or not message.from_user:
        return
    uids = await database.get_owner_clients_ids(message.from_user.id)
    await message.answer(f"🚀 Рассылка на {len(uids)} чел...")
    for uid in uids:
        try:
            await bot.send_message(uid, message.text)
            await asyncio.sleep(0.05)
        except Exception:
            continue
    await message.answer("✅ Готово!")
    await state.clear()


# --- ИЗМЕНЕНИЕ БАЛАНСА (БЫСТРОЕ) ---
@admin_router.callback_query(F.data == "admin_change_balance")
async def cb_change_balance_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminEdit.waiting_for_balance_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("💰 Введите <b>ID клиента</b>:")


@admin_router.message(AdminEdit.waiting_for_balance_id)
async def process_balance_id(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit() or not message.from_user:
        return
    client = await database.get_user_by_client_id(int(message.text))
    if not client or (
        client["owner_id"] != message.from_user.id
        and message.from_user.id != config.ADMIN_ID
    ):
        await message.answer("❌ Ошибка.")
        await state.clear()
        return

    await state.update_data(target_tg_id=client["tg_id"], target_client_id=message.text)
    await state.set_state(AdminEdit.waiting_for_balance_amount)
    await message.answer(
        f"📋 <b>ID клиента:</b> {message.text}\n"
        f"💰 <b>Текущий баланс:</b> {client['balance']} ₽\n\n"
        f"⌨️ <b>Введите сумму для изменения (+/-):</b>"
    )


@admin_router.message(AdminEdit.waiting_for_balance_amount)
async def process_balance_amount(message: Message, state: FSMContext):
    if not message.text or not message.text.replace("-", "").isdigit():
        return
    amount = int(message.text)
    data = await state.get_data()
    await database.add_funds(data["target_tg_id"], amount)
    user = await database.get_user_info(data["target_tg_id"])
    if user:
        await message.answer(f"✅ Баланс: <b>{user['balance']} руб.</b>")
    await state.clear()


# --- УДАЛЕНИЕ КЛИЕНТА ---
@admin_router.callback_query(F.data == "admin_delete_start")
async def cb_delete_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminEdit.waiting_for_delete_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("🗑 Введите <b>ID</b> для удаления:")


@admin_router.message(AdminEdit.waiting_for_delete_id)
async def process_delete_user(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit() or not message.from_user:
        return
    client = await database.get_user_by_client_id(int(message.text))
    if not client or (
        client["owner_id"] != message.from_user.id
        and message.from_user.id != config.ADMIN_ID
    ):
        await message.answer("❌ Ошибка.")
        await state.clear()
        return

    builder = InlineKeyboardBuilder()
    builder.button(text="✅ ПОДТВЕРДИТЬ", callback_data=f"conf_del_{message.text}")
    builder.button(text="↩ ОТМЕНА", callback_data="admin_main")
    await message.answer(
        f"❗ Удалить клиента {message.text}?", reply_markup=builder.as_markup()
    )
    await state.clear()


@admin_router.callback_query(F.data.startswith("conf_del_"))
async def cb_confirm_delete(call: CallbackQuery):
    if not call.data:
        return
    client_id = int(call.data.split("_")[2])
    success = await database.delete_user_by_client_id(client_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.edit_text("✅ Удалено." if success else "❌ Ошибка.")


# --- УПРАВЛЕНИЕ ТАРИФОМ И ID ---
@admin_router.callback_query(F.data.startswith("set_tariff_"))
async def cb_set_tariff(call: CallbackQuery, state: FSMContext):
    if not call.data:
        return
    user_id = int(call.data.split("_")[2])
    await state.update_data(target_tg_id=user_id)
    await state.set_state(AdminEdit.waiting_for_tariff)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("💰 Тариф (руб/мес):")


@admin_router.message(AdminEdit.waiting_for_tariff)
async def proc_set_tariff(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit():
        return
    data = await state.get_data()
    await database.update_user_tariff(data["target_tg_id"], int(message.text))
    await message.answer("✅ Тариф обновлен!")
    await state.clear()


@admin_router.callback_query(F.data.startswith("set_client_id_"))
async def cb_set_id(call: CallbackQuery, state: FSMContext):
    if not call.data:
        return
    user_id = int(call.data.split("_")[3])
    await state.update_data(target_user_id=user_id)
    await state.set_state(AdminEdit.waiting_for_id)
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("⌨ Новый ID клиента:")


@admin_router.message(AdminEdit.waiting_for_id)
async def proc_set_id(message: Message, state: FSMContext):
    if not message.text or not message.text.isdigit():
        return
    data = await state.get_data()
    await database.update_client_id(data["target_user_id"], int(message.text))
    await message.answer("✅ ID присвоен!")
    await state.clear()
