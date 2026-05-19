import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from database import init_db

# Явные импорты роутеров — не зависят от __init__.py
from handlers.common import router as common_router
from handlers.profile import router as profile_router
from handlers.workout import router as workout_router
from handlers.tracking import router as tracking_router
from handlers.nutrition import router as nutrition_router
from handlers.calculator import router as calculator_router

logging.basicConfig(level=logging.INFO)


async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(common_router)
    dp.include_router(profile_router)
    dp.include_router(workout_router)
    dp.include_router(tracking_router)
    dp.include_router(nutrition_router)
    dp.include_router(calculator_router)

    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())