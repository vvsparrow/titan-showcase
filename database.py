import logging
import asyncio
import sys
from typing import Optional, List, Dict, Any

import asyncpg
from config import config

# Инициализируем pool как Optional
pool: Optional[asyncpg.Pool] = None


def _get_pool() -> asyncpg.Pool:
    """Вспомогательная функция для линтера. Гарантирует, что pool не None."""
    if pool is None:
        raise RuntimeError("Database pool is not initialized")
    return pool


async def init_db() -> None:
    global pool
    retries = 10
    while retries > 0:
        try:
            pool = await asyncpg.create_pool(config.DB_URL)
            logging.info("✅ Успешное подключение к БД.")
            break
        except Exception as e:
            logging.warning(f"⏳ БД недоступна ({e}). Ждем 3 сек... Попыток: {retries}")
            retries -= 1
            await asyncio.sleep(3)

    if pool is None:
        sys.exit(1)

    async with pool.acquire() as conn:
        # 1. Таблица пользователей (добавлено поле name)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                tg_id BIGINT PRIMARY KEY,
                client_id BIGINT UNIQUE,
                name TEXT,
                balance INTEGER DEFAULT 0,
                tariff_price INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'active',
                owner_id BIGINT,
                email VARCHAR(255),
                phone VARCHAR(20),
                address TEXT,
                comment TEXT
            );
        """)

        # 2. Таблица платежей
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id SERIAL PRIMARY KEY,
                user_tg_id BIGINT REFERENCES users(tg_id),
                amount INTEGER,
                method VARCHAR(20) DEFAULT 'sbp',
                status VARCHAR(20) DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT NOW()
            );
        """)

        # --- МИГРАЦИИ (добавляем name и остальные поля) ---
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS name TEXT;")
        await conn.execute(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS owner_id BIGINT;"
        )
        await conn.execute(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(255);"
        )
        await conn.execute(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(20);"
        )
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS address TEXT;")
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS comment TEXT;")
        await conn.execute(
            "ALTER TABLE payments ADD COLUMN IF NOT EXISTS method VARCHAR(20) DEFAULT 'sbp';"
        )

    logging.info("🚀 База TITAN v3.2 готова (с поддержкой поля Name).")


async def get_user_info(tg_id: int) -> Optional[asyncpg.Record]:
    async with _get_pool().acquire() as conn:
        return await conn.fetchrow("SELECT * FROM users WHERE tg_id = $1", tg_id)


async def get_user_by_client_id(client_id: int) -> Optional[asyncpg.Record]:
    async with _get_pool().acquire() as conn:
        return await conn.fetchrow(
            "SELECT * FROM users WHERE client_id = $1", client_id
        )


async def register_user(
    tg_id: int, name: str = "Не указано", owner_id: Optional[int] = None
) -> None:
    """Регистрация нового пользователя с сохранением имени."""
    async with _get_pool().acquire() as conn:
        await conn.execute(
            """
            INSERT INTO users (tg_id, client_id, name, balance, tariff_price, status, owner_id)
            VALUES ($1, $1, $2, 0, 0, 'active', $3)
            ON CONFLICT (tg_id) DO UPDATE SET 
                owner_id = COALESCE(users.owner_id, $3),
                name = COALESCE(users.name, $2)
        """,
            tg_id,
            name,
            owner_id,
        )


async def update_user_name(tg_id: int, name: str) -> None:
    """Обновление имени клиента."""
    async with _get_pool().acquire() as conn:
        await conn.execute("UPDATE users SET name = $2 WHERE tg_id = $1", tg_id, name)


async def update_user_details(
    tg_id: int,
    address: Optional[str] = None,
    phone: Optional[str] = None,
    comment: Optional[str] = None,
) -> None:
    async with _get_pool().acquire() as conn:
        if address:
            await conn.execute(
                "UPDATE users SET address = $2 WHERE tg_id = $1", tg_id, address
            )
        if phone:
            await conn.execute(
                "UPDATE users SET phone = $2 WHERE tg_id = $1", tg_id, phone
            )
        if comment:
            await conn.execute(
                "UPDATE users SET comment = $2 WHERE tg_id = $1", tg_id, comment
            )


async def get_all_users(owner_id: Optional[int] = None) -> List[asyncpg.Record]:
    async with _get_pool().acquire() as conn:
        if owner_id:
            return await conn.fetch(
                "SELECT * FROM users WHERE owner_id = $1 ORDER BY client_id", owner_id
            )
        return await conn.fetch("SELECT * FROM users ORDER BY client_id")


async def get_payment_history(tg_id: int, limit: int = 12) -> List[asyncpg.Record]:
    async with _get_pool().acquire() as conn:
        return await conn.fetch(
            """
            SELECT amount, created_at, method FROM payments
            WHERE user_tg_id = $1 AND status = 'confirmed'
            ORDER BY created_at DESC LIMIT $2
        """,
            tg_id,
            limit,
        )


async def add_funds(tg_id: int, amount: int) -> None:
    async with _get_pool().acquire() as conn:
        await conn.execute(
            """
            UPDATE users
            SET balance = balance + $2,
                status = CASE WHEN (balance + $2) >= 0 THEN 'active' ELSE status END
            WHERE tg_id = $1
        """,
            tg_id,
            amount,
        )


async def add_manual_payment(user_tg_id: int, amount: int) -> None:
    async with _get_pool().acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                """
                INSERT INTO payments (user_tg_id, amount, method, status)
                VALUES ($1, $2, 'manual', 'confirmed')
            """,
                user_tg_id,
                amount,
            )
            await add_funds(user_tg_id, amount)


async def update_user_email(tg_id: int, email: str) -> None:
    async with _get_pool().acquire() as conn:
        await conn.execute("UPDATE users SET email = $2 WHERE tg_id = $1", tg_id, email)


async def update_user_tariff(tg_id: int, new_price: int) -> None:
    async with _get_pool().acquire() as conn:
        await conn.execute(
            "UPDATE users SET tariff_price = $2 WHERE tg_id = $1", tg_id, new_price
        )


async def update_client_id(tg_id: int, new_client_id: int) -> None:
    async with _get_pool().acquire() as conn:
        await conn.execute(
            "UPDATE users SET client_id = $2 WHERE tg_id = $1", tg_id, new_client_id
        )


async def get_debtors() -> List[asyncpg.Record]:
    async with _get_pool().acquire() as conn:
        return await conn.fetch("SELECT * FROM users WHERE balance < 0")


async def apply_penalty(tg_id: int, penalty_amount: int = 200) -> None:
    async with _get_pool().acquire() as conn:
        await conn.execute(
            "UPDATE users SET balance = balance - $2, status = 'inactive' WHERE tg_id = $1",
            tg_id,
            penalty_amount,
        )


async def create_payment_record(user_tg_id: int, amount: int) -> int:
    async with _get_pool().acquire() as conn:
        val = await conn.fetchval(
            "INSERT INTO payments (user_tg_id, amount, method, status) VALUES ($1, $2, 'sbp', 'pending') RETURNING id",
            user_tg_id,
            amount,
        )
        return int(val)


async def confirm_payment_record(payment_id: int) -> Optional[Dict[str, Any]]:
    async with _get_pool().acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "SELECT * FROM payments WHERE id = $1", payment_id
            )
            if not row or row["status"] == "confirmed":
                return dict(row) if row else None

            await conn.execute(
                "UPDATE payments SET status = 'confirmed' WHERE id = $1", payment_id
            )
            await add_funds(row["user_tg_id"], row["amount"])
            return dict(row)


async def get_bot_stats(owner_id: Optional[int] = None) -> Dict[str, Any]:
    async with _get_pool().acquire() as conn:
        if owner_id:
            total = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE owner_id = $1", owner_id
            )
            active = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE owner_id = $1 AND status = 'active'",
                owner_id,
            )
            inactive = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE owner_id = $1 AND status = 'inactive'",
                owner_id,
            )
            money = await conn.fetchval(
                "SELECT COALESCE(SUM(tariff_price), 0) FROM users WHERE owner_id = $1",
                owner_id,
            )
            debtors = await conn.fetch(
                "SELECT client_id, balance FROM users WHERE owner_id = $1 AND balance < 0",
                owner_id,
            )
        else:
            total = await conn.fetchval("SELECT COUNT(*) FROM users")
            active = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE status = 'active'"
            )
            inactive = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE status = 'inactive'"
            )
            money = await conn.fetchval(
                "SELECT COALESCE(SUM(tariff_price), 0) FROM users"
            )
            debtors = await conn.fetch(
                "SELECT client_id, balance FROM users WHERE balance < 0"
            )

        return {
            "total": total or 0,
            "active": active or 0,
            "inactive": inactive or 0,
            "money": money or 0,
            "debtors": debtors,
        }


async def delete_user_by_client_id(client_id: int) -> bool:
    async with _get_pool().acquire() as conn:
        tg_id = await conn.fetchval(
            "SELECT tg_id FROM users WHERE client_id = $1", client_id
        )
        if not tg_id:
            return False
        async with conn.transaction():
            await conn.execute("DELETE FROM payments WHERE user_tg_id = $1", tg_id)
            await conn.execute("DELETE FROM users WHERE tg_id = $1", tg_id)
        return True


async def get_owner_clients_ids(owner_id: int) -> List[int]:
    async with _get_pool().acquire() as conn:
        rows = await conn.fetch("SELECT tg_id FROM users WHERE owner_id = $1", owner_id)
        return [int(r["tg_id"]) for r in rows]


async def perform_monthly_deduction() -> List[asyncpg.Record]:
    async with _get_pool().acquire() as conn:
        return await conn.fetch("""
            UPDATE users SET balance = balance - tariff_price
            WHERE tariff_price > 0 RETURNING tg_id, client_id, balance, tariff_price, owner_id
        """)
