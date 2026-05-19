from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from handlers.common import check_active_state, MAIN_MENU, MENU_BUTTONS

router = Router()


class CalcState(StatesGroup):
    waiting_for_gender = State()
    waiting_for_age = State()
    waiting_for_height = State()
    waiting_for_weight = State()
    waiting_for_activity = State()
    waiting_for_goal = State()


# ─── Клавиатуры ───────────────────────────────────────────────────────────────

def gender_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👨 Мужской", callback_data="calc_gender:male"),
            InlineKeyboardButton(text="👩 Женский", callback_data="calc_gender:female"),
        ]
    ])


def activity_keyboard() -> InlineKeyboardMarkup:
    levels = [
        ("🛋 Минимальная (нет спорта)", "1.2"),
        ("🚶 Лёгкая (1–3 раза в неделю)", "1.375"),
        ("🏃 Средняя (3–5 раз в неделю)", "1.55"),
        ("💪 Высокая (6–7 раз в неделю)", "1.725"),
        ("🔥 Очень высокая (2 раза в день)", "1.9"),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, callback_data=f"calc_activity:{val}")]
        for label, val in levels
    ])


def goal_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📉 Похудение", callback_data="calc_goal:loss")],
        [InlineKeyboardButton(text="⚖️ Поддержание веса", callback_data="calc_goal:maintain")],
        [InlineKeyboardButton(text="📈 Набор массы", callback_data="calc_goal:gain")],
    ])


# ─── Вход в калькулятор ───────────────────────────────────────────────────────

async def calculator_menu(message: Message, state: FSMContext):
    await state.set_state(CalcState.waiting_for_gender)
    await message.answer(
        "🔢 *Калькулятор нормы КБЖУ*\n\n"
        "Рассчитаю твою суточную норму калорий, белков, жиров и углеводов "
        "по формуле Миффлина–Сан Жеора.\n\n"
        "Шаг 1 из 4 — Выбери пол:",
        parse_mode="Markdown",
        reply_markup=gender_keyboard()
    )


@router.message(F.text.lower().strip() == "🔢 калькулятор кбжу")
async def calc_handler(message: Message, state: FSMContext):
    if await check_active_state(message, state):
        return
    await calculator_menu(message, state)


# ─── Шаг 1: Пол ───────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("calc_gender:"))
async def calc_gender(callback: CallbackQuery, state: FSMContext):
    gender = callback.data.split(":")[1]
    await state.update_data(gender=gender)
    await state.set_state(CalcState.waiting_for_age)
    await callback.message.edit_text(
        "Шаг 2 из 4 — Введи свой *возраст* (лет):",
        parse_mode="Markdown"
    )
    await callback.answer()


# ─── Шаг 2: Возраст ───────────────────────────────────────────────────────────

@router.message(CalcState.waiting_for_age)
async def calc_age(message: Message, state: FSMContext):
    if message.text.strip().lower() in MENU_BUTTONS:
        if await check_active_state(message, state):
            return
    try:
        age = int(message.text.strip())
        if age < 10 or age > 100:
            raise ValueError
    except ValueError:
        return await message.answer("Введи корректный возраст (от 10 до 100):")

    await state.update_data(age=age)
    await state.set_state(CalcState.waiting_for_height)
    await message.answer("Шаг 3 из 4 — Введи свой *рост* (см), например: `175`:", parse_mode="Markdown")


# ─── Шаг 3: Рост ──────────────────────────────────────────────────────────────

@router.message(CalcState.waiting_for_height)
async def calc_height(message: Message, state: FSMContext):
    if message.text.strip().lower() in MENU_BUTTONS:
        if await check_active_state(message, state):
            return
    try:
        height = int(message.text.strip())
        if height < 100 or height > 250:
            raise ValueError
    except ValueError:
        return await message.answer("Введи корректный рост в см (от 100 до 250):")

    await state.update_data(height=height)
    await state.set_state(CalcState.waiting_for_weight)
    await message.answer("Шаг 4 из 4 — Введи свой *вес* (кг), например: `75.5`:", parse_mode="Markdown")


# ─── Шаг 4: Вес ───────────────────────────────────────────────────────────────

@router.message(CalcState.waiting_for_weight)
async def calc_weight(message: Message, state: FSMContext):
    if message.text.strip().lower() in MENU_BUTTONS:
        if await check_active_state(message, state):
            return
    try:
        weight = float(message.text.replace(",", "."))
        if weight < 30 or weight > 300:
            raise ValueError
    except ValueError:
        return await message.answer("Введи корректный вес в кг (от 30 до 300):")

    await state.update_data(weight=weight)
    await state.set_state(CalcState.waiting_for_activity)
    await message.answer("Выбери уровень физической активности:", reply_markup=activity_keyboard())


# ─── Шаг 5: Активность ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("calc_activity:"))
async def calc_activity(callback: CallbackQuery, state: FSMContext):
    factor = float(callback.data.split(":")[1])
    await state.update_data(activity=factor)
    await state.set_state(CalcState.waiting_for_goal)
    await callback.message.edit_text("Какая у тебя цель?", reply_markup=goal_keyboard())
    await callback.answer()


# ─── Шаг 6: Цель + результат ──────────────────────────────────────────────────

@router.callback_query(F.data.startswith("calc_goal:"))
async def calc_result(callback: CallbackQuery, state: FSMContext):
    goal = callback.data.split(":")[1]
    data = await state.get_data()
    await state.clear()

    gender = data["gender"]
    age = data["age"]
    height = data["height"]
    weight = data["weight"]
    activity = data["activity"]

    # Формула Миффлина–Сан Жеора
    if gender == "male":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    tdee = bmr * activity  # Суточная норма (поддержание)

    if goal == "loss":
        target_kcal = tdee - 400
        goal_label = "📉 Похудение"
        goal_tip = "Дефицит 400 ккал — безопасное снижение ~0.3–0.5 кг/нед."
    elif goal == "gain":
        target_kcal = tdee + 300
        goal_label = "📈 Набор массы"
        goal_tip = "Профицит 300 ккал — чистый набор без лишнего жира."
    else:
        target_kcal = tdee
        goal_label = "⚖️ Поддержание"
        goal_tip = "Ешь ровно столько, сколько тратишь."

    # Расчёт БЖУ
    protein = round(weight * 2.0)  # 2 г/кг
    fat = round(target_kcal * 0.25 / 9)  # 25% калорий из жиров
    carbs = round((target_kcal - protein * 4 - fat * 9) / 4)

    gender_label = "👨 Мужской" if gender == "male" else "👩 Женский"

    text = (
        f"🔢 *Результат расчёта КБЖУ*\n\n"
        f"Пол: {gender_label} | Возраст: {age} лет\n"
        f"Рост: {height} см | Вес: {weight} кг\n"
        f"Цель: {goal_label}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🔥 *Калории: {round(target_kcal)} ккал/день*\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🥩 Белки:    *{protein} г*\n"
        f"🧈 Жиры:     *{fat} г*\n"
        f"🍞 Углеводы: *{carbs} г*\n\n"
        f"💡 _{goal_tip}_\n\n"
        f"_Базовый обмен (BMR): {round(bmr)} ккал_\n"
        f"_Суточная норма (TDEE): {round(tdee)} ккал_"
    )

    await callback.message.edit_text(text, parse_mode="Markdown")
    await callback.message.answer("Выбери следующий раздел 👇", reply_markup=MAIN_MENU)
    await callback.answer()