
import asyncio
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler


# ==============================
# 1. SOZLAMALAR
# ==============================

TOKEN = "9070526700:AAHtxwR_MHpvbL4jjb8eRM_g0qNqzD7KYss"

SUPERADMIN_ID = 8554697766  # Superadmin Telegram ID

bot = Bot(token=TOKEN)
dp = Dispatcher()

scheduler = AsyncIOScheduler(
    timezone=ZoneInfo("Asia/Tashkent")
)

DB_NAME = "class_bot.db"


# ==============================
# 2. DATABASE
# ==============================

db = sqlite3.connect(DB_NAME)
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    name TEXT,
    role TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT,
    lesson_number INTEGER,
    subject TEXT,
    lesson_time TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS homework (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT,
    task TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS grades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student TEXT,
    subject TEXT,
    grade INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT
)
""")

db.commit()


# ==============================
# 3. YORDAMCHI FUNKSIYALAR
# ==============================

def get_role(user_id):
    if user_id == SUPERADMIN_ID:
        return "superadmin"

    cursor.execute(
        "SELECT role FROM users WHERE user_id=?",
        (user_id,)
    )

    result = cursor.fetchone()
    return result[0] if result else None


def get_day(date):
    days = [
        "Dushanba", "Seshanba", "Chorshanba",
        "Payshanba", "Juma", "Shanba", "Yakshanba"
    ]
    return days[date.weekday()]


def main_menu(role):
    buttons = [
        [
            InlineKeyboardButton(
                text="📚 Bugungi dars",
                callback_data="today"
            ),
            InlineKeyboardButton(
                text="📅 Ertangi dars",
                callback_data="tomorrow"
            )
        ],
        [
            InlineKeyboardButton(
                text="📝 Uyga vazifa",
                callback_data="homework"
            ),
            InlineKeyboardButton(
                text="🎓 Baholar",
                callback_data="grades"
            )
        ],
        [
            InlineKeyboardButton(
                text="📢 E'lonlar",
                callback_data="announcements"
            )
        ]
    ]

    if role in ["teacher", "superadmin"]:
        buttons.append([
            InlineKeyboardButton(
                text="➕ Vazifa qo'shish",
                callback_data="add_homework"
            ),
            InlineKeyboardButton(
                text="➕ Baho qo'shish",
                callback_data="add_grade"
            )
        ])

    if role == "superadmin":
        buttons.append([
            InlineKeyboardButton(
                text="📢 E'lon yuborish",
                callback_data="add_announcement"
            ),
            InlineKeyboardButton(
                text="📅 Jadval qo'shish",
                callback_data="add_schedule"
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_schedule(date):
    day = get_day(date)

    cursor.execute("""
        SELECT lesson_number, subject, lesson_time
        FROM schedule
        WHERE day=?
        ORDER BY lesson_number
    """, (day,))

    lessons = cursor.fetchall()

    if not lessons:
        return f"📅 {day}\n\nDars jadvali hali kiritilmagan."

    text = f"📅 {day} dars jadvali:\n\n"

    for number, subject, time in lessons:
        text += f"{number}. {subject} — {time}\n"

    return text


# ==============================
# 4. START VA RO'YXATDAN O'TISH
# ==============================

@dp.message(Command("start"))
async def start(message: Message):

    if message.from_user.id == SUPERADMIN_ID:
        await message.answer(
            "👑 Assalomu alaykum, Superadmin!",
            reply_markup=main_menu("superadmin")
        )
        return

    cursor.execute(
        "SELECT role FROM users WHERE user_id=?",
        (message.from_user.id,)
    )

    user = cursor.fetchone()

    if user:
        await message.answer(
            "📚 Sinf yordamchisi botiga xush kelibsiz!",
            reply_markup=main_menu(user[0])
        )
        return

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="🎓 O'quvchi",
                callback_data="role_student"
            )],
            [InlineKeyboardButton(
                text="👨‍👩‍👧 Ota-ona",
                callback_data="role_parent"
            )],
            [InlineKeyboardButton(
                text="👩‍🏫 O'qituvchi",
                callback_data="role_teacher"
            )]
        ]
    )

    await message.answer(
        "Assalomu alaykum!\n\n"
        "Botdan foydalanish uchun rolingizni tanlang:",
        reply_markup=keyboard
    )


@dp.callback_query(F.data.startswith("role_"))
async def select_role(callback: CallbackQuery):

    role = callback.data.replace("role_", "")

    cursor.execute("""
        INSERT OR REPLACE INTO users
        (user_id, name, role)
        VALUES (?, ?, ?)
    """, (
        callback.from_user.id,
        callback.from_user.full_name,
        role
    ))

    db.commit()

    await callback.message.edit_text(
        "✅ Ro'yxatdan o'tdingiz!\n"
        "Sinf yordamchisi botiga xush kelibsiz."
    )

    await callback.message.answer(
        "Asosiy menyu:",
        reply_markup=main_menu(role)
    )

    await callback.answer()


# ==============================
# 5. BUGUNGI VA ERTANGI DARS
# ==============================

@dp.message(Command("bugun"))
async def today(message: Message):
    await message.answer(
        get_schedule(datetime.now(ZoneInfo("Asia/Tashkent")))
    )


@dp.message(Command("ertaga"))
async def tomorrow(message: Message):
    date = datetime.now(
        ZoneInfo("Asia/Tashkent")
    ) + timedelta(days=1)

    await message.answer(get_schedule(date))


# ==============================
# 6. UYGA VAZIFALAR
# ==============================

@dp.message(Command("vazifa"))
async def homework(message: Message):

    cursor.execute(
        "SELECT subject, task FROM homework ORDER BY id DESC"
    )

    tasks = cursor.fetchall()

    if not tasks:
        await message.answer("📝 Hozircha vazifalar yo'q.")
        return

    text = "📝 UYGA VAZIFALAR:\n\n"

    for subject, task in tasks:
        text += f"📚 {subject}\n{task}\n\n"

    await message.answer(text)


@dp.message(Command("vazifa_qosh"))
async def add_homework(message: Message):

    if get_role(message.from_user.id) not in [
        "teacher", "superadmin"
    ]:
        await message.answer("⛔ Sizda ruxsat yo'q.")
        return

    try:
        data = message.text.split(" ", 1)[1]
        subject, task = data.split("|", 1)

        cursor.execute("""
            INSERT INTO homework (subject, task)
            VALUES (?, ?)
        """, (subject.strip(), task.strip()))

        db.commit()

        await message.answer("✅ Uyga vazifa qo'shildi!")

    except (IndexError, ValueError):
        await message.answer(
            "Format:\n/vazifa_qosh Matematika | 25-misol"
        )


# ==============================
# 7. BAHOLAR
# ==============================

@dp.message(Command("baholar"))
async def grades(message: Message):

    cursor.execute("""
        SELECT student, subject, grade
        FROM grades
        ORDER BY id DESC
    """)

    results = cursor.fetchall()

    if not results:
        await message.answer("🎓 Hozircha baholar yo'q.")
        return

    text = "🎓 BAHOLAR:\n\n"

    for student, subject, grade in results:
        text += f"👤 {student}\n"
        text += f"📚 {subject}: {grade}\n\n"

    await message.answer(text)


@dp.message(Command("baho_qosh"))
async def add_grade(message: Message):

    if get_role(message.from_user.id) not in [
        "teacher", "superadmin"
    ]:
        await message.answer("⛔ Sizda ruxsat yo'q.")
        return

    try:
        data = message.text.split(" ", 1)[1]
        student, subject, grade = data.split("|")

        grade = int(grade.strip())

        if not 1 <= grade <= 5:
            raise ValueError

        cursor.execute("""
            INSERT INTO grades (student, subject, grade)
            VALUES (?, ?, ?)
        """, (
            student.strip(),
            subject.strip(),
            grade
        ))

        db.commit()

        await message.answer("✅ Baho saqlandi!")

    except (IndexError, ValueError):
        await message.answer(
            "Format:\n/baho_qosh Ali | Matematika | 5"
        )


# ==============================
# 8. E'LONLAR
# ==============================

@dp.message(Command("elon"))
async def announcements(message: Message):

    cursor.execute(
        "SELECT text FROM announcements ORDER BY id DESC"
    )

    results = cursor.fetchall()

    if not results:
        await message.answer("📢 Hozircha e'lonlar yo'q.")
        return

    text = "📢 E'LONLAR:\n\n"

    for item in results:
        text += "🔔 " + item[0] + "\n\n"

    await message.answer(text)


@dp.message(Command("elon_qosh"))
async def add_announcement(message: Message):

    if get_role(message.from_user.id) != "superadmin":
        await message.answer("⛔ Faqat Superadmin uchun!")
        return

    try:
        text = message.text.split(" ", 1)[1]

        cursor.execute("""
            INSERT INTO announcements (text)
            VALUES (?)
        """, (text,))

        db.commit()

        cursor.execute("SELECT user_id FROM users")
        users = cursor.fetchall()

        for user in users:
            try:
                await bot.send_message(
                    user[0],
                    "📢 YANGI E'LON!\n\n" + text
                )
            except Exception:
                pass

        await message.answer("✅ E'lon yuborildi!")

    except IndexError:
        await message.answer(
            "Format:\n/elon_qosh Ertaga yig'ilish bo'ladi."
        )


# ==============================
# 9. DARS JADVALINI QO'SHISH
# ==============================

@dp.message(Command("jadval_qosh"))
async def add_schedule(message: Message):

    if get_role(message.from_user.id) != "superadmin":
        await message.answer("⛔ Faqat Superadmin uchun!")
        return

    try:
        data = message.text.split(" ", 1)[1]

        day, number, subject, time = data.split("|")

        cursor.execute("""
            INSERT INTO schedule
            (day, lesson_number, subject, lesson_time)
            VALUES (?, ?, ?, ?)
        """, (
            day.strip().capitalize(),
            int(number.strip()),
            subject.strip(),
            time.strip()
        ))

        db.commit()

        await message.answer("✅ Dars jadvalga qo'shildi!")

    except (IndexError, ValueError):
        await message.answer(
            "Format:\n"
            "/jadval_qosh Dushanba | 1 | Matematika | 08:00"
        )


# ==============================
# 10. INLINE TUGMALAR
# ==============================

@dp.callback_query(F.data.in_([
    "today", "tomorrow", "homework",
    "grades", "announcements"
]))
async def menu_buttons(callback: CallbackQuery):

    data = callback.data

    if data == "today":
        text = get_schedule(
            datetime.now(ZoneInfo("Asia/Tashkent"))
        )

    elif data == "tomorrow":
        date = datetime.now(
            ZoneInfo("Asia/Tashkent")
        ) + timedelta(days=1)

        text = get_schedule(date)

    elif data == "homework":
        cursor.execute(
            "SELECT subject, task FROM homework"
        )
        results = cursor.fetchall()

        text = "📝 UYGA VAZIFALAR:\n\n"

        for subject, task in results:
            text += f"📚 {subject}: {task}\n\n"

        if not results:
            text = "Hozircha vazifalar yo'q."

    elif data == "grades":
        cursor.execute(
            "SELECT student, subject, grade FROM grades"
        )
        results = cursor.fetchall()

        text = "🎓 BAHOLAR:\n\n"

        for student, subject, grade in results:
            text += f"{student} — {subject}: {grade}\n"

        if not results:
            text = "Hozircha baholar yo'q."

    else:
        cursor.execute(
            "SELECT text FROM announcements"
        )
        results = cursor.fetchall()

        text = "📢 E'LONLAR:\n\n"

        for item in results:
            text += item[0] + "\n\n"

        if not results:
            text = "Hozircha e'lonlar yo'q."

    await callback.message.answer(text)
    await callback.answer()


# ==============================
# 11. SCHEDULER
# ==============================

async def send_daily_schedule(date):

    text = get_schedule(date)

    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()

    for user in users:
        try:
            await bot.send_message(user[0], text)
        except Exception:
            pass


async def morning_notification():
    date = datetime.now(
        ZoneInfo("Asia/Tashkent")
    )

    await send_daily_schedule(date)


async def evening_notification():
    date = datetime.now(
        ZoneInfo("Asia/Tashkent")
    ) + timedelta(days=1)

    await send_daily_schedule(date)


# ==============================
# 12. BOTNI ISHGA TUSHIRISH
# ==============================

async def main():

    scheduler.add_job(
        morning_notification,
        "cron",
        hour=7,
        minute=0
    )

    scheduler.add_job(
        evening_notification,
        "cron",
        hour=20,
        minute=0
    )

    scheduler.start()

    print("Sinf yordamchisi boti ishga tushdi!")

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
