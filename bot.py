import asyncio
import logging
from contextlib import contextmanager
import os
import random
import sqlite3
import string
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}
CODE_PREFIX = os.getenv("CODE_PREFIX", "PVZ")
TICKET_PRICE = int(os.getenv("TICKET_PRICE", "5000"))
DB_PATH = os.getenv("DB_PATH", "pvz.db")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


# ---------- БД ----------

def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_db():
    conn = db()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL UNIQUE,
                name TEXT NOT NULL,
                code TEXT NOT NULL UNIQUE,
                tickets INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )"""
        )


def get_user_by_tg(telegram_id: int):
    with get_db() as conn:
        return conn.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)).fetchone()


def get_user_by_code(code: str):
    with get_db() as conn:
        return conn.execute("SELECT * FROM users WHERE code = ?", (code.strip().upper(),)).fetchone()


def generate_code(conn: sqlite3.Connection) -> str:
    while True:
        code = CODE_PREFIX + "-" + "".join(random.choices(string.digits, k=4))
        exists = conn.execute("SELECT 1 FROM users WHERE code = ?", (code,)).fetchone()
        if not exists:
            return code


def create_user(telegram_id: int, name: str) -> str:
    with get_db() as conn:
        code = generate_code(conn)
        conn.execute(
            "INSERT INTO users (telegram_id, name, code, created_at) VALUES (?, ?, ?, ?)",
            (telegram_id, name, code, datetime.now().isoformat(timespec="seconds")),
        )
        return code


def add_tickets(code: str, count: int) -> bool:
    with get_db() as conn:
        cur = conn.execute("UPDATE users SET tickets = tickets + ? WHERE code = ?", (count, code.strip().upper()))
        return cur.rowcount > 0


def all_users_with_tickets():
    with get_db() as conn:
        return conn.execute("SELECT * FROM users WHERE tickets > 0 ORDER BY tickets DESC").fetchall()


def top_users(limit: int = 10):
    with get_db() as conn:
        return conn.execute("SELECT * FROM users ORDER BY tickets DESC LIMIT ?", (limit,)).fetchall()


def total_users() -> int:
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]


def total_tickets() -> int:
    with get_db() as conn:
        return conn.execute("SELECT COALESCE(SUM(tickets),0) AS s FROM users").fetchone()["s"]


def reset_all_tickets() -> None:
    with get_db() as conn:
        conn.execute("UPDATE users SET tickets = 0")


# ---------- Хелперы ----------

router = Router()


def is_admin(message: Message) -> bool:
    return bool(message.from_user) and message.from_user.id in ADMIN_IDS


async def deny(message: Message) -> None:
    await message.answer("⛔ Нет доступа")


class Reg(StatesGroup):
    name = State()


def tickets_word(n: int) -> str:
    n = abs(n) % 100
    if 11 <= n <= 14:
        return "билетов"
    n %= 10
    if n == 1:
        return "билет"
    if 2 <= n <= 4:
        return "билета"
    return "билетов"


def my_card(user) -> str:
    return (
        f"🎫 Твой код: <b>{user['code']}</b>\n"
        f"👤 {user['name']}\n\n"
        f"Билетов в текущем розыгрыше: <b>{user['tickets']}</b> {tickets_word(user['tickets'])}\n"
        f"1 билет = каждые {TICKET_PRICE:,} ₽ заказа в ПВЗ".replace(",", " ")
    )


# ---------- Клиентские команды ----------

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = get_user_by_tg(message.from_user.id)
    if user:
        await message.answer(
            "С возвращением! Вот твой статус:\n\n" + my_card(user) +
            "\n\nКоманды: /my — мой код и билеты, /top — таблица лидеров"
        )
        return

    await state.set_state(Reg.name)
    await message.answer(
        "👋 Добро пожаловать в розыгрыш ПВЗ!\n\n"
        "Чтобы участвовать, напиши своё имя и фамилию одним сообщением.\n"
        "Оно будет видно организаторам при выдаче билетов."
    )


@router.message(Reg.name)
async def reg_name(message: Message, state: FSMContext):
    name = " ".join(message.text.split()) if message.text else ""
    if len(name) < 2:
        await message.answer("Напиши имя и фамилию, пожалуйста (минимум 2 символа).")
        return
    if get_user_by_tg(message.from_user.id):
        await state.clear()
        user = get_user_by_tg(message.from_user.id)
        await message.answer("Ты уже зарегистрирован:\n\n" + my_card(user))
        return
    code = create_user(message.from_user.id, name[:100])
    await state.clear()
    await message.answer(
        "✅ Регистрация завершена!\n\n"
        f"Твой личный код: <b>{code}</b>\n\n"
        "Как участвовать:\n"
        "1. Получаешь заказ в ПВЗ\n"
        "2. Называешь сотруднику свой код\n"
        "3. За каждые 5 000 ₽ заказа тебе начисляют билет\n"
        "4. В конце периода случайный билет выигрывает приз 🎁\n\n"
        "Покажи этот код сотруднику или просто продиктуй его.\n"
        "Команды: /my — статус, /top — лидеры"
    )


@router.message(Command("my"))
async def cmd_my(message: Message):
    user = get_user_by_tg(message.from_user.id)
    if not user:
        await message.answer("Ты ещё не зарегистрирован. Нажми /start")
        return
    await message.answer(my_card(user))


@router.message(Command("top"))
async def cmd_top(message: Message):
    rows = top_users(10)
    if not rows:
        await message.answer("Пока никто не участвует 😢")
        return
    lines = ["🏆 <b>Таблица лидеров</b>\n"]
    for i, u in enumerate(rows, 1):
        medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(i, f"{i}.")
        lines.append(f"{medal} {u['name']} — <b>{u['tickets']}</b> {tickets_word(u['tickets'])}")
    await message.answer("\n".join(lines))


# ---------- Админ-команды ----------

@router.message(Command("add"))
async def cmd_add(message: Message, command: CommandObject):
    """Выдать билеты: /add PVZ-1234 2"""
    if not is_admin(message):
        return await deny(message)
    args = (command.args or "").split()
    if len(args) != 2:
        await message.answer("Формат: /add КОД КОЛИЧЕСТВО\nНапример: /add PVZ-1234 2")
        return
    code, count_str = args
    try:
        count = int(count_str)
        if count <= 0 or count > 100:
            raise ValueError
    except ValueError:
        await message.answer("Количество — целое число от 1 до 100")
        return
    if add_tickets(code, count):
        user = get_user_by_code(code)
        await message.answer(
            f"✅ Начислено <b>{count}</b> {tickets_word(count)} игроку {user['name']} ({code})\n"
            f"Теперь у него <b>{user['tickets']}</b> {tickets_word(user['tickets'])}"
        )
    else:
        await message.answer(f"❌ Код {code.upper()} не найден. Проверь код или /stats")


@router.message(Command("draw"))
async def cmd_draw(message: Message, command: CommandObject, bot: Bot):
    """Провести розыгрыш и обнулить билеты. /draw [приз]"""
    if not is_admin(message):
        return await deny(message)
    prize = " ".join((command.args or "").split()) or "Яндекс Станцию Лайт 2"
    users = all_users_with_tickets()
    if not users:
        await message.answer("❌ В розыгрыше нет билетов. Сначала начислите через /add")
        return

    total = sum(u["tickets"] for u in users)
    roll = random.randint(1, total)
    acc = 0
    winner = None
    for u in users:
        acc += u["tickets"]
        if roll <= acc:
            winner = u
            break

    reset_all_tickets()

    text = (
        f"🎉 <b>Розыгрыш завершён!</b>\n\n"
        f"Приз: {prize}\n"
        f"Участников: {len(users)}, всего билетов: {total}\n\n"
        f"🏆 Победитель: <b>{winner['name']}</b> ({winner['code']})\n"
        f"🎫 Выигрышный билет №{roll} из {total}\n"
        f"Telegram ID победителя: <code>{winner['telegram_id']}</code>\n\n"
        "Билеты всех участников обнулены — новый период начался!"
    )
    await message.answer(text)

    try:
        await bot.send_message(
            winner["telegram_id"],
            f"🎉 Поздравляем, {winner['name']}!\n\nТы выиграл(а) в розыгрыше ПВЗ: <b>{prize}</b>!\n"
            "Обратись к организатору, чтобы получить приз."
        )
    except Exception as e:
        log.warning("Не удалось уведомить победителя: %s", e)

    # Уведомить остальных участников (без спама при большом числе — только топ)
    for u in users:
        if u["id"] == winner["id"]:
            continue
        try:
            await bot.send_message(
                u["telegram_id"],
                f"Розыгрыш завершён! Победитель: {winner['name']} ({winner['code']}).\n"
                "Твой счётчик обнулён — новый розыгрыш уже начался! Удачи в следующий раз 🍀"
            )
        except Exception:
            pass


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if not is_admin(message):
        return await deny(message)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT COUNT(*) AS users, COALESCE(SUM(tickets),0) AS tickets FROM users"
        ).fetchone()
        active = conn.execute("SELECT COUNT(*) AS c FROM users WHERE tickets > 0").fetchone()["c"]
    await message.answer(
        f"📊 Статистика\n\n"
        f"Всего участников: <b>{rows['users']}</b>\n"
        f"Активных в розыгрыше: <b>{active}</b>\n"
        f"Всего билетов в игре: <b>{rows['tickets']}</b>"
    )


@router.message(Command("find"))
async def cmd_find(message: Message, command: CommandObject):
    """Найти участника по коду или имени: /find PVZ-1234"""
    if not is_admin(message):
        return await deny(message)
    arg = (command.args or "").strip()
    if not arg:
        await message.answer("Формат: /find КОД или часть имени")
        return
    with get_db() as conn:
        if "-" in arg:
            user = conn.execute("SELECT * FROM users WHERE code = ?", (arg.upper(),)).fetchone()
        else:
            user = conn.execute(
                "SELECT * FROM users WHERE name LIKE ? LIMIT 1", (f"%{arg}%",)
            ).fetchone()
    if not user:
        await message.answer("❌ Не найдено")
        return
    await message.answer(
        f"👤 {user['name']}\nКод: {user['code']}\nБилетов: {user['tickets']}\n"
        f"Telegram ID: {user['telegram_id']}\nРегистрация: {user['created_at']}"
    )


# ---------- Запуск ----------

async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не задан. Скопируй .env.example в .env и вставь токен.")
    init_db()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    log.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
