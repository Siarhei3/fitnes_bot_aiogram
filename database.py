import aiosqlite
from config import DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id    INTEGER PRIMARY KEY,
                name       TEXT,
                username   TEXT,
                age        INTEGER,
                weight     REAL,
                height     INTEGER,
                goal       TEXT,
                created_at TEXT DEFAULT (DATE('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS weight_log (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                weight  REAL,
                date    TEXT DEFAULT (DATE('now')),
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS food_log (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id   INTEGER,
                food_name TEXT,
                calories  INTEGER,
                protein   REAL,
                fat       REAL,
                carbs     REAL,
                date      TEXT DEFAULT (DATE('now')),
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS workout_log (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                program TEXT,
                day     INTEGER,
                date    TEXT DEFAULT (DATE('now')),
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)

        # ── Миграции ─────────────────────────────────────────────────────────
        async with db.execute("PRAGMA table_info(users)") as cur:
            columns = {row[1] for row in await cur.fetchall()}

        if "username" not in columns:
            await db.execute("ALTER TABLE users ADD COLUMN username TEXT DEFAULT ''")
        if "created_at" not in columns:
            await db.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
            await db.execute("UPDATE users SET created_at = DATE('now') WHERE created_at IS NULL")

        await db.commit()


# ─── Пользователи ─────────────────────────────────────────────────────────────

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            return await cur.fetchone()


async def upsert_user(user_id: int, **kwargs):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                "SELECT user_id FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            exists = await cur.fetchone()

        if exists:
            if kwargs:
                sets = ", ".join(f"{k} = ?" for k in kwargs)
                await db.execute(
                    f"UPDATE users SET {sets} WHERE user_id = ?",
                    (*kwargs.values(), user_id)
                )
        else:
            # Новый пользователь — created_at проставляется автоматически
            await db.execute(
                "INSERT INTO users (user_id) VALUES (?)", (user_id,)
            )
            if kwargs:
                sets = ", ".join(f"{k} = ?" for k in kwargs)
                await db.execute(
                    f"UPDATE users SET {sets} WHERE user_id = ?",
                    (*kwargs.values(), user_id)
                )
        await db.commit()


# ─── Вес ──────────────────────────────────────────────────────────────────────

async def log_weight(user_id: int, weight: float):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
                "SELECT id FROM weight_log WHERE user_id = ? AND date = DATE('now')",
                (user_id,)
        ) as cur:
            row = await cur.fetchone()
        if row:
            await db.execute(
                "UPDATE weight_log SET weight = ? WHERE id = ?",
                (weight, row[0])
            )
        else:
            await db.execute(
                "INSERT INTO weight_log (user_id, weight) VALUES (?, ?)",
                (user_id, weight)
            )
        await db.commit()


async def get_weight_history(user_id: int, limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                """SELECT weight, date FROM weight_log
                   WHERE user_id = ? ORDER BY date DESC LIMIT ?""",
                (user_id, limit)
        ) as cur:
            return await cur.fetchall()


async def get_weight_since(user_id: int, since_date: str):
    """
    Возвращает словарь date_str -> weight начиная с since_date по сегодня.
    Только дни начиная с даты регистрации.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                """SELECT date, weight FROM weight_log
                   WHERE user_id = ? AND date >= ?
                   ORDER BY date ASC""",
                (user_id, since_date)
        ) as cur:
            rows = await cur.fetchall()
    return {r["date"]: r["weight"] for r in rows}


async def get_weight_calendar(user_id: int, days: int = 14):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                """SELECT date, weight FROM weight_log
                   WHERE user_id = ?
                   AND date >= DATE('now', ? || ' days')
                   ORDER BY date ASC""",
                (user_id, f"-{days - 1}")
        ) as cur:
            rows = await cur.fetchall()
    return {r["date"]: r["weight"] for r in rows}


async def delete_weight_history(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM weight_log WHERE user_id = ?", (user_id,)
        )
        await db.commit()


# ─── Питание ──────────────────────────────────────────────────────────────────

async def log_food(user_id: int, food_name: str, calories: int,
                   protein: float, fat: float, carbs: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO food_log (user_id, food_name, calories, protein, fat, carbs)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, food_name, calories, protein, fat, carbs)
        )
        await db.commit()


async def get_today_food(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                "SELECT * FROM food_log WHERE user_id = ? AND date = DATE('now')",
                (user_id,)
        ) as cur:
            return await cur.fetchall()


async def delete_food_entry(entry_id: int, user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM food_log WHERE id = ? AND user_id = ?",
            (entry_id, user_id)
        )
        await db.commit()


async def delete_today_food(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM food_log WHERE user_id = ? AND date = DATE('now')",
            (user_id,)
        )
        await db.commit()


async def get_today_totals(user_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
                """SELECT COALESCE(SUM(calories),0) as kcal,
                          COALESCE(SUM(protein),0)  as protein,
                          COALESCE(SUM(fat),0)       as fat,
                          COALESCE(SUM(carbs),0)     as carbs
                   FROM food_log WHERE user_id = ? AND date = DATE('now')""",
                (user_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else {"kcal": 0, "protein": 0, "fat": 0, "carbs": 0}