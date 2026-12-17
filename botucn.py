import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# --- SOZLAMALAR ---
BOT_TOKEN = "9207826197:AAHlhSC7N_AMOMdaKikKdQ0KujzTDAa8wJY"
DB_NAME = "viktorina_bot.db"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")


# --- MA'LUMOTLAR BAZASI (SQLite) ---
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT,
            score INTEGER DEFAULT 0
        )
    """)

    # tag: 'general', 'today', 'tomorrow'
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            tag TEXT,
            question TEXT,
            opt_a TEXT,
            opt_b TEXT,
            opt_c TEXT,
            opt_d TEXT,
            correct TEXT,
            points INTEGER DEFAULT 10
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM questions")
    if cursor.fetchone()[0] == 0:
        sample_questions = [
            # Matematika
            (
                "Matematika",
                "general",
                "12² + 5² qiymati nechaga teng?",
                "144",
                "169",
                "196",
                "125",
                "B",
                10,
            ),
            (
                "Matematika",
                "today",
                "Uchburchakning ichki burchaklari yig'indisi necha gradus?",
                "90°",
                "180°",
                "270°",
                "360°",
                "B",
                15,
            ),
            (
                "Matematika",
                "tomorrow",
                "Tub sonni toping:",
                "15",
                "21",
                "29",
                "39",
                "C",
                15,
            ),
            # Tarix
            (
                "Tarix",
                "general",
                "Samarqand Registon maydonida nechta madrasa joylashgan?",
                "2 ta",
                "3 ta",
                "4 ta",
                "5 ta",
                "B",
                10,
            ),
            (
                "Tarix",
                "today",
                "Amir Temur qaysi yilda tavallud topgan?",
                "1326-yil",
                "1336-yil",
                "1346-yil",
                "1356-yil",
                "B",
                15,
            ),
            (
                "Tarix",
                "tomorrow",
                "Qadimgi Misrda yozuv tizimi qanday atalgan?",
                "Mixxat",
                "Iyeroglif",
                "Runik",
                "Kirill",
                "B",
                15,
            ),
            # Informatika
            (
                "Informatika",
                "general",
                "1 kilobayt necha baytga teng?",
                "1000 bayt",
                "1024 bayt",
                "512 bayt",
                "2048 bayt",
                "B",
                10,
            ),
            (
                "Informatika",
                "today",
                "Python tilida ro'yxat (list) qaysi qavs bilan yoziladi?",
                "{ }",
                "( )",
                "[ ]",
                "< >",
                "C",
                15,
            ),
            (
                "Informatika",
                "tomorrow",
                "SQLite qanday tizim?",
                "Matn muharriri",
                "Ma'lumotlar bazasi",
                "Brauzer",
                "Operatsion tizim",
                "B",
                15,
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO questions
            (subject, tag, question, opt_a, opt_b, opt_c, opt_d, correct, points)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_questions,
        )

    conn.commit()
    conn.close()


# --- YORDAMCHI FUNKSIYALAR ---
def build_question_ui(q_row) -> tuple[str, InlineKeyboardMarkup]:
    q_id, subject, _, question, a, b, c, d, _, points = q_row
    text = (
        f"🎮 **Fan:** {subject} | ⭐ **+{points} ball**\n\n"
        f"❓ **{question}**\n\n"
        f"A) {a}\n"
        f"B) {b}\n"
        f"C) {c}\n"
        f"D) {d}"
    )
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🅰️ A", callback_data=f"ans:{q_id}:A"),
                InlineKeyboardButton(text="🅱️ B", callback_data=f"ans:{q_id}:B"),
            ],
            [
                InlineKeyboardButton(text="©️ C", callback_data=f"ans:{q_id}:C"),
                InlineKeyboardButton(text="🅳 D", callback_data=f"ans:{q_id}:D"),
            ],
        ]
    )
    return text, keyboard


def fetch_question(subject: str | None = None, tag: str | None = None):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    if subject:
        cursor.execute(
            """
            SELECT * FROM questions
            WHERE subject = ?
            ORDER BY RANDOM() LIMIT 1
            """,
            (subject,),
        )
    elif tag:
        cursor.execute(
            """
            SELECT * FROM questions
            WHERE tag = ?
            ORDER BY RANDOM() LIMIT 1
            """,
            (tag,),
        )
    else:
        cursor.execute("SELECT * FROM questions ORDER BY RANDOM() LIMIT 1")

    row = cursor.fetchone()
    conn.close()
    return row


def add_user_score(user_id: int, full_name: str, delta: int) -> int:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO users (user_id, full_name, score)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            full_name = excluded.full_name,
            score = MAX(0, users.score + excluded.score)
        """,
        (user_id, full_name, delta),
    )
    cursor.execute("SELECT score FROM users WHERE user_id = ?", (user_id,))
    new_score = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return new_score


# --- ASOSIY KLAVIATURA ---
main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="/bugun"), KeyboardButton(text="/ertaga")],
        [KeyboardButton(text="/fanlar"), KeyboardButton(text="/reyting")],
        [KeyboardButton(text="/ball"), KeyboardButton(text="/start")],
    ],
    resize_keyboard=True,
)


# --- KOMANDALAR ---
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    add_user_score(message.from_user.id, message.from_user.full_name, 0)
    await message.answer(
        f"Assalomu alaykum, **{message.from_user.full_name}**! 🎉\n"
        "O'yin tarzidagi **Viktorina boti**ga xush kelibsiz!\n\n"
        "📌 **Buyruqlar:**\n"
        "• `/bugun` — Bugungi kun viktorinasi\n"
        "• `/ertaga` — Ertangi kun maxsus savoli\n"
        "• `/fanlar` — Fanlar bo'yicha test tanlash\n"
        "• `/ball` — Jami balingizni ko'rish\n"
        "• `/reyting` — Top ishtirokchilar jadvali",
        reply_markup=main_kb,
        parse_mode="Markdown",
    )


@dp.message(Command("bugun"))
async def cmd_bugun(message: types.Message):
    today_str = datetime.now().strftime("%d.%m.%Y")
    q_row = fetch_question(tag="today") or fetch_question()
    if not q_row:
        await message.answer("Savollar bazasi hozircha bo'sh.")
        return

    text, kb = build_question_ui(q_row)
    await message.answer(
        f"📅 **Bugungi ({today_str}) viktorina:**\n\n{text}",
        reply_markup=kb,
        parse_mode="Markdown",
    )


@dp.message(Command("ertaga"))
async def cmd_ertaga(message: types.Message):
    tomorrow_str = (datetime.now() + timedelta(days=1)).strftime("%d.%m.%Y")
    q_row = fetch_question(tag="tomorrow") or fetch_question()
    if not q_row:
        await message.answer("Savollar bazasi hozircha bo'sh.")
        return

    text, kb = build_question_ui(q_row)
    await message.answer(
        f"⏭ **Ertangi ({tomorrow_str}) tayyorgarlik savoli:**\n\n{text}",
        reply_markup=kb,
        parse_mode="Markdown",
    )


@dp.message(Command("fanlar"))
async def cmd_fanlar(message: types.Message):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT subject FROM questions ORDER BY subject")
    subjects = [r[0] for r in cursor.fetchall()]
    conn.close()

    if not subjects:
        await message.answer("Hozircha fanlar qo'shilmagan.")
        return

    buttons = [
        [InlineKeyboardButton(text=f"📘 {subj}", callback_data=f"subj:{subj}")]
        for subj in subjects
    ]
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer("🎯 **Qaysi fandan test o'ynamoqchisiz?**", reply_markup=kb, parse_mode="Markdown")


@dp.message(Command("ball"))
async def cmd_ball(message: types.Message):
    score = add_user_score(message.from_user.id, message.from_user.full_name, 0)
    await message.answer(
        f"🏆 **{message.from_user.full_name}**, sizning jami balingiz: **{score} ball**",
        parse_mode="Markdown",
    )


@dp.message(Command("reyting"))
async def cmd_reyting(message: types.Message):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT full_name, score FROM users ORDER BY score DESC LIMIT 10")
    top_users = cursor.fetchall()
    conn.close()

    if not top_users:
        await message.answer("Reyting jadvali hali bo'sh.")
        return

    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏅 **VIKTORINA REYTINGI (TOP-10):**\n"]
    for idx, (name, score) in enumerate(top_users, start=1):
        prefix = medals[idx - 1] if idx <= 3 else f"**{idx}.**"
        lines.append(f"{prefix} {name} — **{score} ball**")

    await message.answer("\n".join(lines), parse_mode="Markdown")


# --- CALLBACK TUGMALARNI ISHLASH ---
@dp.callback_query(F.data.startswith("subj:"))
async def on_subject_selected(callback: CallbackQuery):
    subject = callback.data.split(":", 1)[1]
    q_row = fetch_question(subject=subject)
    if not q_row:
        await callback.answer("Bu fan bo'yicha savol topilmadi.", show_alert=True)
        return

    text, kb = build_question_ui(q_row)
    await callback.message.answer(text, reply_markup=kb, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data.startswith("ans:"))
async def on_answer_clicked(callback: CallbackQuery):
    _, q_id_str, chosen = callback.data.split(":")
    q_id = int(q_id_str)

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT question, correct, points, subject FROM questions WHERE id = ?",
        (q_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        await callback.answer("Savol eskirgan yoki topilmadi.", show_alert=True)
        return

    question, correct, points, subject = row
    user = callback.from_user

    if chosen == correct:
        new_score = add_user_score(user.id, user.full_name, points)
        result_line = f"✅ **To'g'ri javob!** (+{points} ball)\n💰 Jami balingiz: **{new_score}**"
    else:
        penalty = 5
        new_score = add_user_score(user.id, user.full_name, -penalty)
        result_line = (
            f"❌ **Noto'g'ri javob!** To'g'ri javob: **{correct}** (-{penalty} ball)\n"
            f"💰 Jami balingiz: **{new_score}**"
        )

    next_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Yana savol o'ynash", callback_data=f"subj:{subject}")]
        ]
    )

    await callback.message.edit_text(
        f"{callback.message.text}\n\n{result_line}",
        reply_markup=next_kb,
        parse_mode="Markdown",
    )
    await callback.answer()


# --- VAQT BO'YICHA AVTOMATIK VIKTORINA (SCHEDULER) ---
async def send_scheduled_quiz():
    q_row = fetch_question()
    if not q_row:
        return

    text, kb = build_question_ui(q_row)
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    conn.close()

    for (uid,) in users:
        try:
            await bot.send_message(
                uid,
                f"⏰ **Kundalik viktorina vaqti keldi!**\n\n{text}",
                reply_markup=kb,
                parse_mode="Markdown",
            )
        except Exception:
            pass


# --- BOTNI ISHGA TUSHIRISH ---
async def main():
    init_db()

    # Har kuni soat 18:00 da foydalanuvchilarga avtomatik savol yuboradi
    scheduler.add_job(send_scheduled_quiz, "cron", hour=18, minute=0)
    scheduler.start()

    print("Viktorina boti ishga tushdi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())