from datetime import date, timedelta

from aiogram import Router, F
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import (
    log_weight, get_weight_history, get_weight_calendar, delete_weight_history
)
from handlers.common import check_active_state, MENU_BUTTONS, MAIN_MENU

router = Router()


class WeightState(StatesGroup):
    waiting_for_weight = State()


# ─── Клавиатуры ───────────────────────────────────────────────────────────────

def weight_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Календарь (14 дней)", callback_data="weight_calendar")],
        [InlineKeyboardButton(text="🗑 Очистить все данные", callback_data="weight_delete_ask")],
    ])


def confirm_delete_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить", callback_data="weight_delete_confirm"),
            InlineKeyboardButton(text="❌ Нет, отмена", callback_data="weight_delete_cancel"),
        ]
    ])


# ─── Вход ─────────────────────────────────────────────────────────────────────

async def weight_menu(message: Message, state: FSMContext):
    await state.set_state(WeightState.waiting_for_weight)
    await message.answer(
        "⚖️ *Трекинг веса*\n\n"
        "Введи свой текущий вес (кг), например: `82.5`\n"
        "Если сегодня уже вводил — значение обновится.",
        parse_mode="Markdown",
        reply_markup=weight_menu_keyboard()
    )


@router.message(F.text.lower().strip() == "⚖️ вес и прогресс")
async def weight_menu_handler(message: Message, state: FSMContext):
    if await check_active_state(message, state):
        return
    await weight_menu(message, state)


# ─── Сохранение веса ──────────────────────────────────────────────────────────

@router.message(WeightState.waiting_for_weight)
async def save_weight(message: Message, state: FSMContext):
    if message.text and message.text.strip().lower() in MENU_BUTTONS:
        if await check_active_state(message, state):
            return

    try:
        weight = float(message.text.replace(",", "."))
        if weight < 30 or weight > 300:
            raise ValueError
    except ValueError:
        return await message.answer(
            "Введи корректный вес, например: `75.5`", parse_mode="Markdown"
        )

    await log_weight(message.from_user.id, weight)
    await state.clear()

    history = await get_weight_history(message.from_user.id, 2)
    response = f"✅ Записал: *{weight} кг* на сегодня ({date.today().strftime('%d.%m.%Y')})\n\n"

    if len(history) >= 2:
        prev = history[1]["weight"]
        diff = round(weight - prev, 1)
        sign = "+" if diff > 0 else ""
        response += f"Динамика: *{sign}{diff} кг*  "
        response += "📉" if diff < 0 else ("📈" if diff > 0 else "➡️")
    else:
        response += "Это первая запись — так держать! 💪"

    await message.answer(response, parse_mode="Markdown", reply_markup=MAIN_MENU)


# ─── Календарь ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "weight_calendar")
async def show_calendar(callback: CallbackQuery):
    uid = callback.from_user.id
    data = await get_weight_calendar(uid, days=14)

    today = date.today()
    text = "📅 *Вес за последние 14 дней:*\n\n"

    for i in range(13, -1, -1):
        day = today - timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        label = day.strftime("%d.%m")

        if day_str in data:
            mark = "🟢" if i == 0 else "⚪"
            text += f"{mark} {label} — *{data[day_str]} кг*\n"
        else:
            text += f"⬜ {label} — _не введено_\n"

    back = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="weight_back")]
    ])
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=back)
    await callback.answer()


@router.callback_query(F.data == "weight_back")
async def weight_back(callback: CallbackQuery, state: FSMContext):
    await state.set_state(WeightState.waiting_for_weight)
    await callback.message.edit_text(
        "⚖️ *Трекинг веса*\n\n"
        "Введи свой текущий вес (кг), например: `82.5`\n"
        "Если сегодня уже вводил — значение обновится.",
        parse_mode="Markdown",
        reply_markup=weight_menu_keyboard()
    )
    await callback.answer()


# ─── Удаление данных ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "weight_delete_ask")
async def weight_delete_ask(callback: CallbackQuery):
    await callback.message.answer(
        "⚠️ *Удалить все данные о весе?*\n\n"
        "Это действие нельзя отменить.",
        parse_mode="Markdown",
        reply_markup=confirm_delete_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "weight_delete_confirm")
async def weight_delete_confirm(callback: CallbackQuery):
    await delete_weight_history(callback.from_user.id)
    await callback.message.edit_text(
        "🗑 Все данные о весе удалены.",
        reply_markup=None
    )
    await callback.answer("Удалено!")


@router.callback_query(F.data == "weight_delete_cancel")
async def weight_delete_cancel(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer("Отмена — данные сохранены.")