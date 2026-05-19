from aiogram import Router, F
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import (
    log_food, get_today_food, delete_food_entry, delete_today_food
)
from handlers.common import check_active_state, MENU_BUTTONS, MAIN_MENU

router = Router()

FOOD_DB = {
    "курица": (165, 31, 3.6, 0),
    "гречка": (343, 13, 3.4, 71),
    "рис": (344, 6.7, 0.7, 79),
    "яйцо": (155, 13, 11, 1.1),
    "творог": (101, 18, 2, 3.3),
    "овсянка": (389, 17, 7, 66),
    "говядина": (250, 26, 17, 0),
    "лосось": (208, 20, 13, 0),
    "бананы": (89, 1.1, 0.3, 23),
    "яблоко": (52, 0.3, 0.2, 14),
    "молоко": (61, 3.2, 3.3, 4.7),
    "хлеб": (265, 9, 3.2, 49),
    "макароны": (338, 10.4, 1.1, 69.7),
    "тунец": (144, 30, 1, 0),
    "протеин": (370, 75, 4, 10),
}


class NutritionState(StatesGroup):
    waiting_for_food = State()
    waiting_for_weight = State()


_temp: dict[int, str] = {}


# ─── Клавиатуры ───────────────────────────────────────────────────────────────

def food_list_keyboard(entries: list) -> InlineKeyboardMarkup:
    """Список сегодняшних записей с кнопкой удаления каждой."""
    buttons = [
        [InlineKeyboardButton(
            text=f"🗑 {r['food_name']} ({r['calories']} ккал)",
            callback_data=f"del_food:{r['id']}"
        )]
        for r in entries
    ]
    buttons.append([
        InlineKeyboardButton(text="🗑 Очистить всё за сегодня", callback_data="del_food_all_ask")
    ])
    buttons.append([
        InlineKeyboardButton(text="◀️ Назад", callback_data="nutrition_back")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_del_all_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить всё", callback_data="del_food_all_confirm"),
            InlineKeyboardButton(text="❌ Нет, отмена", callback_data="del_food_all_cancel"),
        ]
    ])


# ─── Главная страница питания ─────────────────────────────────────────────────

async def nutrition_menu(message: Message, state: FSMContext):
    today = await get_today_food(message.from_user.id)

    text = "🥗 *Питание — сегодня*\n\n"
    if today:
        total_kcal = sum(r["calories"] for r in today)
        total_p = sum(r["protein"] for r in today)
        total_f = sum(r["fat"] for r in today)
        total_c = sum(r["carbs"] for r in today)
        text += (
            f"🔥 *{total_kcal} ккал* | "
            f"Б: {total_p:.0f}г | Ж: {total_f:.0f}г | У: {total_c:.0f}г\n\n"
            "📋 *Приёмы пищи:*\n"
        )
        for r in today:
            text += f"• {r['food_name']} — {r['calories']} ккал\n"
        text += "\n"
    else:
        text += "Сегодня ещё ничего не записано.\n\n"

    available = ", ".join(FOOD_DB.keys())
    text += f"Введи название продукта чтобы добавить:\n_{available}_"

    # Кнопка редактирования только если есть записи
    keyboard_buttons = []
    if today:
        keyboard_buttons.append([
            InlineKeyboardButton(text="✏️ Редактировать записи", callback_data="nutrition_edit")
        ])
    markup = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons) if keyboard_buttons else None

    await state.set_state(NutritionState.waiting_for_food)
    await message.answer(text, parse_mode="Markdown", reply_markup=markup)


@router.message(F.text.lower().strip() == "🥗 питание")
async def nutrition_handler(message: Message, state: FSMContext):
    if await check_active_state(message, state):
        return
    await nutrition_menu(message, state)


# ─── Ввод продукта ────────────────────────────────────────────────────────────

@router.message(NutritionState.waiting_for_food)
async def ask_product_weight(message: Message, state: FSMContext):
    normalized = message.text.strip().lower() if message.text else ""
    if normalized in MENU_BUTTONS:
        if await check_active_state(message, state):
            return

    if normalized not in FOOD_DB:
        available = ", ".join(FOOD_DB.keys())
        return await message.answer(
            f"Продукт не найден 🤔\n\nДоступные продукты:\n_{available}_",
            parse_mode="Markdown"
        )

    _temp[message.from_user.id] = normalized
    await state.set_state(NutritionState.waiting_for_weight)
    await message.answer(
        f"Сколько грамм *{normalized}*? Введи число:", parse_mode="Markdown"
    )


@router.message(NutritionState.waiting_for_weight)
async def save_food(message: Message, state: FSMContext):
    normalized = message.text.strip().lower() if message.text else ""
    if normalized in MENU_BUTTONS:
        if await check_active_state(message, state):
            return

    try:
        grams = float(message.text.replace(",", "."))
        if grams <= 0 or grams > 5000:
            raise ValueError
    except ValueError:
        return await message.answer(
            "Введи корректный вес в граммах, например: `150`", parse_mode="Markdown"
        )

    product = _temp.pop(message.from_user.id, None)
    if not product:
        await state.clear()
        return await message.answer("Что-то пошло не так. Начни заново.")

    kcal_per_100, p, f, c = FOOD_DB[product]
    ratio = grams / 100
    calories = int(kcal_per_100 * ratio)
    protein = round(p * ratio, 1)
    fat = round(f * ratio, 1)
    carbs = round(c * ratio, 1)

    await log_food(
        message.from_user.id,
        f"{product} ({int(grams)}г)", calories, protein, fat, carbs
    )
    await state.clear()

    await message.answer(
        f"✅ Записал: *{product}* {int(grams)}г\n\n"
        f"🔥 {calories} ккал | Б: {protein}г | Ж: {fat}г | У: {carbs}г\n\n"
        "Напиши *🥗 Питание* чтобы увидеть итог за день.",
        parse_mode="Markdown",
        reply_markup=MAIN_MENU
    )


# ─── Редактирование ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "nutrition_edit")
async def nutrition_edit(callback: CallbackQuery):
    entries = await get_today_food(callback.from_user.id)
    if not entries:
        await callback.answer("Записей нет!")
        return

    await callback.message.edit_text(
        "✏️ *Редактирование питания*\n\n"
        "Нажми на запись чтобы удалить её:",
        parse_mode="Markdown",
        reply_markup=food_list_keyboard(entries)
    )
    await callback.answer()


@router.callback_query(F.data == "nutrition_back")
async def nutrition_back(callback: CallbackQuery, state: FSMContext):
    await callback.message.delete()
    await nutrition_menu(callback.message, state)
    await callback.answer()


# ─── Удаление одной записи ────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("del_food:"))
async def delete_one_food(callback: CallbackQuery):
    entry_id = int(callback.data.split(":")[1])
    await delete_food_entry(entry_id, callback.from_user.id)

    # Обновляем список
    entries = await get_today_food(callback.from_user.id)
    if entries:
        await callback.message.edit_reply_markup(
            reply_markup=food_list_keyboard(entries)
        )
        await callback.answer("Запись удалена!")
    else:
        await callback.message.edit_text("Все записи за сегодня удалены.")
        await callback.answer("Готово!")


# ─── Удаление всего за сегодня ────────────────────────────────────────────────

@router.callback_query(F.data == "del_food_all_ask")
async def del_food_all_ask(callback: CallbackQuery):
    await callback.message.answer(
        "⚠️ *Удалить все записи питания за сегодня?*",
        parse_mode="Markdown",
        reply_markup=confirm_del_all_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "del_food_all_confirm")
async def del_food_all_confirm(callback: CallbackQuery):
    await delete_today_food(callback.from_user.id)
    await callback.message.edit_text("🗑 Все записи питания за сегодня удалены.")
    await callback.answer("Удалено!")


@router.callback_query(F.data == "del_food_all_cancel")
async def del_food_all_cancel(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer("Отмена — записи сохранены.")