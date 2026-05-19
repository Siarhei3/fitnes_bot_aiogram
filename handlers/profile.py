from datetime import date, timedelta

from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from database import upsert_user, get_user, get_weight_history, get_today_totals, get_weight_since
from handlers.common import check_active_state, MAIN_MENU

router = Router()


async def show_profile(message: Message, state: FSMContext):
    user_id = message.from_user.id
    tg = message.from_user

    await upsert_user(user_id, name=tg.first_name, username=tg.username or "")
    user = await get_user(user_id)

    # ── Дата регистрации ──────────────────────────────────────────────────────
    created_at = user["created_at"] if user and user["created_at"] else date.today().isoformat()
    reg_date = date.fromisoformat(created_at)
    today = date.today()

    # ── Последний вес ─────────────────────────────────────────────────────────
    history = await get_weight_history(user_id, 1)
    if history:
        last_w = history[0]["weight"]
        last_wdate = date.fromisoformat(history[0]["date"])
        weight_str = f"{last_w} кг ({last_wdate.strftime('%d.%m.%Y')})"
    else:
        weight_str = "не записан"

    # ── Вес с даты регистрации по сегодня ─────────────────────────────────────
    weight_data = await get_weight_since(user_id, created_at)

    # Строим список только от reg_date до today включительно
    week_text = ""
    delta = (today - reg_date).days  # сколько дней прошло с регистрации

    for i in range(delta + 1):
        day = reg_date + timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        label = day.strftime("%d.%m")

        if day_str in weight_data:
            mark = "🟢" if day == today else "⚪"
            week_text += f"{mark} {label}: {weight_data[day_str]} кг\n"
        else:
            mark = "🟡" if day == today else "⬜"
            week_text += f"{mark} {label}: не введено\n"

    # Если пользователь только зарегистрировался — одна строка
    if not week_text:
        week_text = f"⬜ {today.strftime('%d.%m')}: не введено\n"

    # ── КБЖУ за сегодня ───────────────────────────────────────────────────────
    totals = await get_today_totals(user_id)
    if totals["kcal"] > 0:
        nutrition_str = (
            f"{round(totals['kcal'])} ккал "
            f"| Б: {round(totals['protein'])}г "
            f"| Ж: {round(totals['fat'])}г "
            f"| У: {round(totals['carbs'])}г"
        )
    else:
        nutrition_str = "не записано"

    display_name = tg.first_name or "пользователь"
    username_str = f"@{tg.username}" if tg.username else "не указан"
    reg_str = reg_date.strftime("%d.%m.%Y")

    text = (
        f"👤 Привет, *{display_name}*!\n\n"
        f"Username: {username_str}\n"
        f"В боте с: {reg_str}\n\n"
        f"⚖️ *Последний вес:* {weight_str}\n\n"
        f"📅 *История веса:*\n{week_text}\n"
        f"🥗 *Питание сегодня:*\n{nutrition_str}"
    )

    await message.answer(text, parse_mode="Markdown", reply_markup=MAIN_MENU)


@router.message(F.text.lower().strip() == "👤 профиль")
async def profile_handler(message: Message, state: FSMContext):
    if await check_active_state(message, state):
        return
    await show_profile(message, state)