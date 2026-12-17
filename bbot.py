
import asyncio
import logging
from datetime import datetime

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# BOT SOZLAMALARI
TOKEN = "9260061791:AAF-BekdyqNrop3LpLDmvDHJIj7HDYOYo4g"
DB_NAME = "expenses.db"

bot = Bot(token=TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")

# FOYDALANUVCHI HOLATLARI
user_states = {}

# ASOSIY MENYU
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="💰 Harajat qo‘shish")],
        [KeyboardButton(text="📊 Hisobot")],
        [KeyboardButton(text="📅 Bugungi harajatlar")],
        [KeyboardButton(text="📋 Harajatlar tarixi")],
        [KeyboardButton(text="❓ Yordam")]
    ],
    resize_keyboard=True
)


# DATABASE
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                description TEXT,
                date TEXT
            )
        """)
        await db.commit()


# START
@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        f"Assalomu alaykum, {message.from_user.first_name}!\n\n"
        "💰 Cho‘ntak yordamchisiga xush kelibsiz!\n"
        "Bu bot orqali harajatlaringizni nazorat qilishingiz mumkin.",
        reply_markup=main_menu
    )


# HARJAT QO‘SHISH
@dp.message(F.text == "💰 Harajat qo‘shish")
async def add_expense(message: Message):
    user_states[message.from_user.id] = "amount"
    await message.answer("💵 Harajat miqdorini kiriting (so‘m):")


# MIQDOR VA SABABNI QABUL QILISH
@dp.message(F.text)
async def expense_handler(message: Message):
    uid = message.from_user.id
    state = user_states.get(uid)

    if state == "amount":
        try:
            amount = float(message.text.replace(" ", "").replace(",", "."))
            if amount <= 0:
                raise ValueError
            user_states[uid] = {
                "state": "description",
                "amount": amount
            }
            await message.answer("📝 Harajat sababini kiriting:")
        except ValueError:
            await message.answer("❌ To‘g‘ri miqdor kiriting!")

    elif isinstance(state, dict) and state.get("state") == "description":
        amount = state["amount"]
        description = message.text
        date = datetime.now().strftime("%Y-%m-%d %H:%M")

        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute(
                "INSERT INTO expenses (user_id, amount, description, date) VALUES (?, ?, ?, ?)",
                (uid, amount, description, date)
            )
            await db.commit()

        user_states.pop(uid, None)

        await message.answer(
            f"✅ Harajat saqlandi!\n\n"
            f"💵 Miqdor: {amount:,.0f} so‘m\n"
            f"📝 Sabab: {description}\n"
            f"📅 Sana: {date}",
            reply_markup=main_menu
        )


# BUGUNGI HARJATLAR
@dp.message(F.text == "📅 Bugungi harajatlar")
async def today_expenses(message: Message):
    today = datetime.now().strftime("%Y-%m-%d")

    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT amount, description FROM expenses WHERE user_id=? AND date LIKE ?",
            (message.from_user.id, today + "%")
        )
        rows = await cursor.fetchall()

    if not rows:
        await message.answer("Bugun hali harajat kiritilmagan.")
        return

    total = sum(row[0] for row in rows)

    text = "📅 BUGUNGI HARJATLAR:\n\n"
    for amount, description in rows:
        text += f"• {description}: {amount:,.0f} so‘m\n"

    text += f"\n💰 Jami: {total:,.0f} so‘m"
    await message.answer(text)


# UMUMIY HISOBOT
@dp.message(F.text == "📊 Hisobot")
async def report(message: Message):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT SUM(amount), COUNT(*) FROM expenses WHERE user_id=?",
            (message.from_user.id,)
        )
        total, count = await cursor.fetchone()

    await message.answer(
        f"📊 UMUMIY HISOBOT\n\n"
        f"💰 Jami harajat: {(total or 0):,.0f} so‘m\n"
        f"🧾 Harajatlar soni: {count}"
    )


# HARJATLAR TARIXI
@dp.message(F.text == "📋 Harajatlar tarixi")
async def history(message: Message):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT amount, description, date FROM expenses "
            "WHERE user_id=? ORDER BY id DESC LIMIT 15",
            (message.from_user.id,)
        )
        rows = await cursor.fetchall()

    if not rows:
        await message.answer("Hozircha tarix bo‘sh.")
        return

    text = "📋 OXIRGI HARJATLAR:\n\n"
    for amount, description, date in rows:
        text += (
            f"💵 {amount:,.0f} so‘m\n"
            f"📝 {description}\n"
            f"📅 {date}\n\n"
        )

    await message.answer(text)


# YORDAM
@dp.message(F.text == "❓ Yordam")
async def help_command(message: Message):
    await message.answer(
        "🤖 CHO‘NTAK YORDAMCHISI\n\n"
        "💰 Harajat qo‘shish — yangi harajat kiritish.\n"
        "📊 Hisobot — umumiy sarflangan pul.\n"
        "📅 Bugungi harajatlar — bugungi ro‘yxat.\n"
        "📋 Harajatlar tarixi — oxirgi 15 ta harajat."
    )


# KUNLIK ESLATMA
async def daily_reminder():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT DISTINCT user_id FROM expenses"
        )
        users = await cursor.fetchall()

    for user in users:
        try:
            await bot.send_message(
                user[0],
                "⏰ Eslatma!\nBugungi harajatlaringizni kiritishni unutmang!"
            )
        except Exception as e:
            logging.warning(f"Xabar yuborilmadi: {e}")


# BOTNI ISHGA TUSHIRISH
async def main():
    logging.basicConfig(level=logging.INFO)

    await init_db()

    scheduler.add_job(
        daily_reminder,
        "cron",
        hour=20,
        minute=0
    )
    scheduler.start()

    print("Bot ishga tushdi!")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
