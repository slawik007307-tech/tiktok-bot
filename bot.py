import asyncio
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart, Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
import sqlite3
import re

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8325613025:AAHwix9En0TkBfz7cLUcBhxMjInz_vTDyQE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5150729814"))

bot = Bot(token=TOKEN)
dp = Dispatcher()

conn = sqlite3.connect("promo.db")
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS tiktok_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    position INTEGER
)
""")
cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    referrer_id INTEGER,
    completed INTEGER DEFAULT 0,
    tiktok_url TEXT,
    access_level INTEGER DEFAULT 0,
    balance INTEGER DEFAULT 0
)
""")
cur.execute("""
CREATE TABLE IF NOT EXISTS clicks (
    user_id INTEGER,
    username TEXT,
    clicked INTEGER DEFAULT 0,
    PRIMARY KEY (user_id, username)
)
""")
conn.commit()

def init_accounts():
    cur.execute("SELECT COUNT(*) FROM tiktok_accounts")
    if cur.fetchone()[0] == 0:
        accounts = [ "cats_team_007", "123h0102", "user67958004122926", "ruddjsjgu", "kinoman713"], "kinoman713"]
        for i, a in enumerate(accounts, start=1):
            cur.execute("INSERT INTO tiktok_accounts (username, position) VALUES (?, ?)", (a, i))
        conn.commit()
init_accounts()

def get_user_accounts(user_id):
    cur.execute("SELECT referrer_id FROM users WHERE user_id=?", (user_id,))
    ref_id = cur.fetchone()[0]
    
    base_accounts = [r[0] for r in cur.execute("SELECT username FROM tiktok_accounts ORDER BY position ASC")]

    if ref_id == ADMIN_ID:
        return base_accounts
    else:
        cur.execute("SELECT tiktok_url FROM users WHERE user_id=?", (ref_id,))
        ref_acc_row = cur.fetchone()
        if ref_acc_row and ref_acc_row[0]:
            ref_username = ref_acc_row[0].split("@")[-1]
            fixed_last = base_accounts[5]
            return [ref_username] + base_accounts[0:4] + [fixed_last]
        else:
            return base_accounts

def get_progress(user_id):
    cur.execute("SELECT COUNT(*) FROM clicks WHERE user_id=? AND clicked=1", (user_id,))
    clicked = cur.fetchone()[0]
    accounts = get_user_accounts(user_id)
    total = len(accounts)
    return clicked, total

def check_access_level(user_id):
    cur.execute("SELECT COUNT(*) FROM users WHERE referrer_id=?", (user_id,))
    invite_count = cur.fetchone()[0]
    if invite_count >= 20:
        cur.execute("UPDATE users SET access_level=1 WHERE user_id=?", (user_id,))
        conn.commit()

def add_referral_bonus(new_user_id):
    cur.execute("SELECT referrer_id FROM users WHERE user_id=?", (new_user_id,))
    first_level = cur.fetchone()[0]
    if first_level:
        cur.execute("UPDATE users SET balance = balance + 10 WHERE user_id=?", (first_level,))
        cur.execute("SELECT referrer_id FROM users WHERE user_id=?", (first_level,))
        second_level = cur.fetchone()[0]
        if second_level:
            cur.execute("UPDATE users SET balance = balance + 5 WHERE user_id=?", (second_level,))
    conn.commit()

def get_main_menu(user_id):
    cur.execute("SELECT access_level FROM users WHERE user_id=?", (user_id,))
    access_level = cur.fetchone()[0]

    kb = InlineKeyboardBuilder()
    kb.button(text="🔗 Моя ссылка", callback_data="my_link")
    kb.button(text="👥 Мои рефералы", callback_data="my_refs")
    kb.button(text="💰 Баланс", callback_data="balance")
    kb.button(text="⚙️ Изменить TikTok ссылку", callback_data="change_tiktok")
    if access_level == 1:
        kb.button(text="🌟 Будущее", callback_data="future")
        kb.button(text="📞 Поддержка", callback_data="support")
    kb.adjust(2)
    return kb.as_markup()

@dp.message(CommandStart())
async def start(message: types.Message):
    user_id = message.from_user.id
    args = message.text.split()
    referrer_id = int(args[1]) if len(args) > 1 else ADMIN_ID

    cur.execute("SELECT completed FROM users WHERE user_id=?", (user_id,))
    user = cur.fetchone()
    if not user:
        cur.execute("INSERT INTO users (user_id, referrer_id) VALUES (?, ?)", (user_id, referrer_id))
        conn.commit()

    await message.answer(
        "Привет! 👋\n"
        "Я помогу тебе развивать твой TikTok-аккаунт.\n\n"
        "Чтобы получить доступ к реферальной ссылке и продвижению, необходимо:\n"
        "1️⃣ Посмотреть хотя бы 5 видео на каждом аккаунте.\n"
        "2️⃣ Поставить лайки видео.\n"
        "3️⃣ Только после этого подписаться на аккаунт.\n\n"
        "После подписки и подтверждения ты сможешь получать бонусы и приглашать друзей!"
    )

    accounts = get_user_accounts(user_id)
    
    for acc in accounts:
        cur.execute("INSERT OR IGNORE INTO clicks (user_id, username, clicked) VALUES (?, ?, 0)", (user_id, acc))
    conn.commit()

    kb = InlineKeyboardBuilder()
    for acc in accounts:
        kb.button(text=f"Перейти к @{acc}", callback_data=f"visit_{acc}")
    kb.adjust(1)
    kb.button(text="✅ Я подписался на всех", callback_data="check_ready")
    await message.answer("Подпишись на эти аккаунты:", reply_markup=kb.as_markup())

@dp.callback_query(lambda c: c.data.startswith("visit_"))
async def track_click(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    acc = callback.data.replace("visit_", "")
    cur.execute("UPDATE clicks SET clicked=1 WHERE user_id=? AND username=?", (user_id, acc))
    conn.commit()
    
    clicked, total = get_progress(user_id)
    tiktok_link = f"https://www.tiktok.com/@{acc}"
    
    await callback.answer(
        f"✅ Посещение отмечено! Прогресс: {clicked}/{total}\n🔗 {tiktok_link}",
        show_alert=True
    )

@dp.callback_query(lambda c: c.data == "check_ready")
async def check_ready(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    clicked, total = get_progress(user_id)
    
    if clicked < total:
        await callback.answer(
            f"⚠️ Нужно посетить все {total} аккаунтов!\nПрогресс: {clicked}/{total}",
            show_alert=True
        )
        return
    
    cur.execute("UPDATE users SET completed=1 WHERE user_id=?", (user_id,))
    conn.commit()
    
    # Проверяем, есть ли уже TikTok ссылка
    cur.execute("SELECT tiktok_url FROM users WHERE user_id=?", (user_id,))
    tiktok_url = cur.fetchone()[0]
    
    if tiktok_url:
        await callback.message.answer(
            "🎉 Отлично! Ты подписался на всех!\n\n"
            "Твой TikTok аккаунт уже сохранен. Можешь использовать меню ниже:",
            reply_markup=get_main_menu(user_id)
        )
    else:
        await callback.message.answer(
            "🎉 Отлично! Ты подписался на всех!\n\n"
            "Теперь отправь ссылку на свой TikTok-аккаунт 👇\n"
            "Формат: https://www.tiktok.com/@твой_ник\nили просто @твой_ник"
        )
    await callback.answer()

@dp.message(lambda m: m.text and ("tiktok.com" in m.text or "@" in m.text))
async def handle_tiktok_link(message: types.Message):
    user_id = message.from_user.id
    
    # Проверяем, завершил ли пользователь задания
    cur.execute("SELECT completed FROM users WHERE user_id=?", (user_id,))
    user_data = cur.fetchone()
    
    if not user_data or not user_data[0]:
        await message.answer("⚠️ Сначала нужно подписаться на все аккаунты! Используй команду /start")
        return
    
    tiktok_url = message.text.strip()
    
    # Извлекаем username из разных форматов ссылок
    username = None
    patterns = [
        r"tiktok\.com/@([\w\.\-]+)",
        r"@([\w\.\-]+)",
        r"vm\.tiktok\.com/[^/]+",
        r"vt\.tiktok\.com/[^/]+"
    ]
    
    for pattern in patterns:
        match = re.search(pattern, tiktok_url)
        if match:
            if "tiktok.com" in pattern:
                username = match.group(1) if match.lastindex else tiktok_url
            else:
                username = match.group(1) if match.lastindex else tiktok_url.replace("@", "")
            break
    
    if not username:
        await message.answer("⚠️ Неверный формат ссылки. Отправь в виде:\nhttps://www.tiktok.com/@nickname\nили просто @nickname")
        return
    
    # Формируем полную ссылку
    full_url = f"https://www.tiktok.com/@{username}" if not tiktok_url.startswith("http") else tiktok_url
    
    cur.execute("UPDATE users SET tiktok_url=? WHERE user_id=?", (full_url, user_id))
    conn.commit()
    
    check_access_level(user_id)
    add_referral_bonus(user_id)
    
    link = f"https://t.me/{(await bot.get_me()).username}?start={user_id}"
    await message.answer(
        f"✅ Ссылка на TikTok сохранена!\n"
        f"📱 Твой аккаунт: {full_url}\n\n"
        f"🔗 Твоя реферальная ссылка:\n{link}\n\n"
        f"Теперь приглашай друзей и зарабатывай 💰"
    )

@dp.message(Command("menu"))
async def menu_command(message: types.Message):
    user_id = message.from_user.id
    cur.execute("SELECT completed FROM users WHERE user_id=?", (user_id,))
    user_data = cur.fetchone()
    
    if not user_data:
        await message.answer("Сначала используй /start")
        return
    
    if not user_data[0]:
        await message.answer("Сначала заверши подписки через /start")
        return
    
    await message.answer("📱 Главное меню:", reply_markup=get_main_menu(user_id))

@dp.callback_query(lambda c: c.data in ["my_link","my_refs","balance","change_tiktok","future","support"])
async def menu_callbacks(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    data = callback.data
    if data == "my_link":
        link = f"https://t.me/{(await bot.get_me()).username}?start={user_id}"
        await callback.message.answer(f"🔗 Твоя реферальная ссылка:\n{link}")
    elif data == "my_refs":
        cur.execute("SELECT user_id FROM users WHERE referrer_id=?", (user_id,))
        refs = cur.fetchall()
        text = "\n".join([f"{i+1}. ID: {r[0]}" for i, r in enumerate(refs)]) or "Нет приглашённых пока."
        await callback.message.answer(f"👥 Твои рефералы:\n{text}")
    elif data == "balance":
        cur.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
        balance = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM users WHERE referrer_id=?", (user_id,))
        ref_count = cur.fetchone()[0]
        await callback.message.answer(f"💰 Баланс: {balance} монет\n👥 Приглашено рефералов: {ref_count}")
    elif data == "change_tiktok":
        await callback.message.answer("Отправь новую ссылку на свой TikTok:")
    elif data == "future":
        await callback.message.answer("🌟 В скором времени появится возможность создавать задания про комментарии, лайки и другие активности в TikTok. Следите за обновлениями!")
    elif data == "support":
        await callback.message.answer("📞 Связь с администратором: @admin_username")
    await callback.answer()

if __name__ == "__main__":
    if TOKEN == "YOUR_TELEGRAM_BOT_TOKEN":
        print("❌ Ошибка: TELEGRAM_BOT_TOKEN не установлен!")
        print("Добавь токен в раздел Environment Variables")
    else:
        print("🚀 Бот запускается на PythonAnywhere...")
        try:
            asyncio.run(dp.start_polling(bot))
        except KeyboardInterrupt:
            print("Бот остановлен")
        finally:
            conn.close()