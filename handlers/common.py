from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from aiogram.fsm.context import FSMContext

from database import upsert_user, get_user, get_weight_history

router = Router()

MAIN_MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🏋️ Тренировки"), KeyboardButton(text="⚖️ Вес и прогресс")],
        [KeyboardButton(text="🥗 Питание"), KeyboardButton(text="🔢 Калькулятор КБЖУ")],
        [KeyboardButton(text="👤 Профиль")],
    ],
    resize_keyboard=True
)

MENU_BUTTONS = {
    "🏋️ тренировки", "⚖️ вес и прогресс",
    "🥗 питание", "🔢 калькулятор кбжу", "👤 профиль"
}

STATE_HINTS = {
    "WeightState:waiting_for_weight": "введи вес (кг), например `82.5`",
    "NutritionState:waiting_for_food": "введи название продукта",
    "NutritionState:waiting_for_weight": "введи количество граммов",
    "CalcState:waiting_for_gender": "выбери пол",
    "CalcState:waiting_for_age": "введи возраст",
    "CalcState:waiting_for_height": "введи рост (см)",
    "CalcState:waiting_for_weight": "введи вес (кг)",
    "CalcState:waiting_for_activity": "выбери уровень активности",
    "CalcState:waiting_for_goal": "выбери цель",
}

BUTTON_LABELS = {
    "🏋️ тренировки": "🏋️ Тренировки",
    "⚖️ вес и прогресс": "⚖️ Вес и прогресс",
    "🥗 питание": "🥗 Питание",
    "🔢 калькулятор кбжу": "🔢 Калькулятор КБЖУ",
    "👤 профиль": "👤 Профиль",
}


def confirm_leave_keyboard(destination: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, перейти", callback_data=f"leave_yes:{destination}"),
            InlineKeyboardButton(text="❌ Нет, продолжить", callback_data="leave_no"),
        ]
    ])


async def check_active_state(message: Message, state: FSMContext) -> bool:
    current = await state.get_state()
    normalized = message.text.strip().lower() if message.text else ""
    if current and normalized in MENU_BUTTONS:
        hint = STATE_HINTS.get(current, "заверши текущее действие")
        label = BUTTON_LABELS.get(normalized, message.text)
        await message.answer(
            f"⚠️ Ты ещё не закончил!\n\n"
            f"Сейчас нужно *{hint}*.\n\n"
            f"Перейти в «{label}» и потерять прогресс?",
            parse_mode="Markdown",
            reply_markup=confirm_leave_keyboard(normalized)
        )
        return True
    return False


async def open_section(section: str, message: Message, state: FSMContext):
    from handlers.tracking import weight_menu
    from handlers.nutrition import nutrition_menu
    from handlers.workout import show_programs
    from handlers.profile import show_profile
    from handlers.calculator import calculator_menu

    if section == "⚖️ вес и прогресс":
        await weight_menu(message, state)
    elif section == "🥗 питание":
        await nutrition_menu(message, state)
    elif section == "🏋️ тренировки":
        await show_programs(message, state)
    elif section == "👤 профиль":
        await show_profile(message, state)
    elif section == "🔢 калькулятор кбжу":
        await calculator_menu(message, state)


@router.callback_query(F.data.startswith("leave_yes:"))
async def leave_yes(callback: CallbackQuery, state: FSMContext):
    destination = callback.data.split(":", 1)[1]
    await state.clear()
    await callback.message.delete()
    await open_section(destination, callback.message, state)
    await callback.answer()


@router.callback_query(F.data == "leave_no")
async def leave_no(callback: CallbackQuery, state: FSMContext):
    current = await state.get_state()
    hint = STATE_HINTS.get(current, "продолжай")
    await callback.message.delete()
    await callback.answer(f"Хорошо, продолжай!")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    user_id = message.from_user.id
    name = message.from_user.first_name

    await upsert_user(user_id, name=name)
    existing = await get_user(user_id)

    greeting = (
        f"С возвращением, *{name}*! 💪"
        if existing and existing["weight"]
        else f"Привет, *{name}*! 💪\nЯ твой персональный фитнес-бот."
    )

    await message.answer(
        f"{greeting}\n\n"
        "Помогу с:\n"
        "• программами тренировок\n"
        "• отслеживанием веса\n"
        "• подсчётом калорий\n"
        "• расчётом нормы КБЖУ\n\n"
        "Выбери раздел 👇",
        reply_markup=MAIN_MENU,
        parse_mode="Markdown"
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message):
    await message.answer("Главное меню:", reply_markup=MAIN_MENU)