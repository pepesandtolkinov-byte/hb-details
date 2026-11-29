import asyncio
import logging
import os
import sys
import html
import re
import sqlite3
import secrets
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton, ChatPermissions,
    ChatMemberUpdated, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)

# ===================== OXYGEN CONFIG =====================
OWNER_ID = 7942812864
OWNER_USERNAME = "valve_xd"
DB_PATH = os.getenv("OXYGEN_DB_PATH", "oxygen.sqlite3")

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row

MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="💎 Gold")],
        [KeyboardButton(text="🧰 Управление"), KeyboardButton(text="🧾 Мои заказы")],
        [KeyboardButton(text="🚨 Scam List"), KeyboardButton(text="🧾 Сообщить о скаме")],
        [KeyboardButton(text="🕶 Анонимный чат"), KeyboardButton(text="🎮 Faceit")],
        [KeyboardButton(text="📖 Помощь"), KeyboardButton(text="🆘 Поддержка")],
    ], resize_keyboard=True
)
GOLD_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="🛒 Купить Gold"), KeyboardButton(text="💸 Продать Gold")],
    [KeyboardButton(text="💰 Цена моей Gold"), KeyboardButton(text="💳 Мои реквизиты продавца")],
    [KeyboardButton(text="↩️ Главное меню")],
], resize_keyboard=True)
MANAGEMENT_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="👥 Мои группы")],
    [KeyboardButton(text="📣 Публикации и розыгрыши")],
    [KeyboardButton(text="🛡 Инструменты администратора")],
    [KeyboardButton(text="↩️ Главное меню")],
], resize_keyboard=True)
ADMIN_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="📋 Проверить жалобы"), KeyboardButton(text="📊 Статистика OXYGEN")],
    [KeyboardButton(text="📣 Публикации и розыгрыши")],
    [KeyboardButton(text="↩️ В управление")],
], resize_keyboard=True)

def main_menu_for(user_id: int):
    rows = [
        [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="💎 Gold")],
        [KeyboardButton(text="🧰 Управление"), KeyboardButton(text="🧾 Мои заказы")],
        [KeyboardButton(text="🚨 Scam List"), KeyboardButton(text="🧾 Сообщить о скаме")],
        [KeyboardButton(text="🕶 Анонимный чат"), KeyboardButton(text="🎮 Faceit")],
        [KeyboardButton(text="📖 Помощь"), KeyboardButton(text="🆘 Поддержка")],
    ]
    if is_owner(user_id):
        rows.append([KeyboardButton(text="👑 Управление владельца")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

ANON_IDLE_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="🔎 Найти случайного собеседника")],
    [KeyboardButton(text="🔗 Моя ссылка для общения")],
    [KeyboardButton(text="↩️ В главное меню")],
], resize_keyboard=True)
ANON_WAIT_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="✖️ Отменить поиск")],
    [KeyboardButton(text="↩️ В главное меню")],
], resize_keyboard=True)
ANON_ACTIVE_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="⏭ Следующий собеседник"), KeyboardButton(text="⛔ Завершить диалог")],
    [KeyboardButton(text="↩️ В главное меню")],
], resize_keyboard=True)

OWNER_MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Добавить администратора"), KeyboardButton(text="➖ Удалить администратора")],
        [KeyboardButton(text="📋 Список администраторов")],
        [KeyboardButton(text="📊 Выдать доступ к статистике"), KeyboardButton(text="📉 Забрать доступ к статистике")],
        [KeyboardButton(text="🟢 Разрешить продавать Gold"), KeyboardButton(text="🔴 Забрать право продажи")],
        [KeyboardButton(text="🛍 Список продавцов")],
        [KeyboardButton(text="📣 Публикации и розыгрыши")],
        [KeyboardButton(text="📊 Статистика OXYGEN")],
        [KeyboardButton(text="🔁 Передать владельца")],
        [KeyboardButton(text="↩️ Главное меню")],
    ],
    resize_keyboard=True
)

# Temporary input steps for button-based owner actions.
owner_steps = {}
mod_steps = {}
chat_steps = {}
campaign_steps = {}
buyer_steps = {}
user_flows = {}

# ===================== DATABASE =====================
def init_db():
    global OWNER_ID
    db.executescript("""
    CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY, added_by INTEGER);
    CREATE TABLE IF NOT EXISTS owner_config(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS owner_transfer_requests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        old_owner_id INTEGER NOT NULL,
        new_owner_id INTEGER NOT NULL UNIQUE,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS owner_stats_access(user_id INTEGER PRIMARY KEY, granted_by INTEGER NOT NULL, granted_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT);
    CREATE TABLE IF NOT EXISTS managed_groups(
        chat_id INTEGER PRIMARY KEY, title TEXT NOT NULL, added_by INTEGER,
        added_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS group_settings(
        chat_id INTEGER PRIMARY KEY, rules TEXT DEFAULT 'Правила пока не установлены.',
        welcome TEXT DEFAULT 'Добро пожаловать, {имя}!', goodbye TEXT DEFAULT 'До встречи, {имя}!',
        antilink INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS warnings(
        id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, user_id INTEGER,
        reason TEXT, by_user INTEGER, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS anon_queue(user_id INTEGER PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS anon_pairs(user_id INTEGER PRIMARY KEY, peer_id INTEGER);
    CREATE TABLE IF NOT EXISTS anon_links(
        token TEXT PRIMARY KEY, owner_id INTEGER NOT NULL UNIQUE,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, status TEXT DEFAULT 'open', created_at TEXT);
    CREATE TABLE IF NOT EXISTS gold(user_id INTEGER PRIMARY KEY, amount INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS reviews(
        id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER, buyer_id INTEGER,
        rating INTEGER, review TEXT, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS gold_sellers(
        user_id INTEGER PRIMARY KEY, display_name TEXT NOT NULL,
        added_at TEXT NOT NULL, price_per_100 REAL NOT NULL DEFAULT 50
    );
    CREATE TABLE IF NOT EXISTS payment_methods(
        id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, details TEXT NOT NULL, active INTEGER DEFAULT 1, created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS seller_payment_methods(
        id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL,
        label TEXT NOT NULL, details TEXT NOT NULL, active INTEGER DEFAULT 1,
        created_at TEXT NOT NULL, owner_name TEXT NOT NULL DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS campaigns(
        id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, channel TEXT NOT NULL,
        title TEXT NOT NULL, body TEXT NOT NULL, prize TEXT DEFAULT '',
        required_channels TEXT DEFAULT '', status TEXT DEFAULT 'active', created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS campaign_entries(
        campaign_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
        created_at TEXT NOT NULL, PRIMARY KEY(campaign_id,user_id)
    );
    CREATE TABLE IF NOT EXISTS gold_orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT, buyer_id INTEGER NOT NULL,
        seller_id INTEGER NOT NULL, amount INTEGER NOT NULL,
        status TEXT DEFAULT 'pending', created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS scam_reports(
        id INTEGER PRIMARY KEY AUTOINCREMENT, target_id INTEGER NOT NULL,
        target_username TEXT DEFAULT '', reason TEXT NOT NULL,
        reported_by INTEGER NOT NULL, status TEXT DEFAULT 'pending',
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS custom_emoji(
        custom_emoji_id TEXT PRIMARY KEY, set_name TEXT NOT NULL,
        emoji TEXT DEFAULT '', file_id TEXT DEFAULT '', added_at TEXT NOT NULL
    );
    """)
    # Safe schema migrations for databases created by earlier OXYGEN versions.
    scam_columns = {row[1] for row in db.execute("PRAGMA table_info(scam_reports)").fetchall()}
    if "order_id" not in scam_columns:
        db.execute("ALTER TABLE scam_reports ADD COLUMN order_id INTEGER")
    if "reviewed_by" not in scam_columns:
        db.execute("ALTER TABLE scam_reports ADD COLUMN reviewed_by INTEGER")
    if "reviewed_at" not in scam_columns:
        db.execute("ALTER TABLE scam_reports ADD COLUMN reviewed_at TEXT")
    if "evidence" not in scam_columns:
        db.execute("ALTER TABLE scam_reports ADD COLUMN evidence TEXT DEFAULT ''")
    seller_columns = {row[1] for row in db.execute("PRAGMA table_info(gold_sellers)").fetchall()}
    if "price_per_100" not in seller_columns:
        db.execute("ALTER TABLE gold_sellers ADD COLUMN price_per_100 REAL NOT NULL DEFAULT 50")
    order_columns = {row[1] for row in db.execute("PRAGMA table_info(gold_orders)").fetchall()}
    if "price_rub" not in order_columns:
        db.execute("ALTER TABLE gold_orders ADD COLUMN price_rub REAL NOT NULL DEFAULT 0")
    if "payment_method_id" not in order_columns:
        db.execute("ALTER TABLE gold_orders ADD COLUMN payment_method_id INTEGER")
    seller_payment_columns = {row[1] for row in db.execute("PRAGMA table_info(seller_payment_methods)").fetchall()}
    if "owner_name" not in seller_payment_columns:
        db.execute("ALTER TABLE seller_payment_methods ADD COLUMN owner_name TEXT NOT NULL DEFAULT ''")
        # Old entries have no verified account-holder name; hide them until the seller re-adds them.
        db.execute("UPDATE seller_payment_methods SET active=0 WHERE owner_name='' OR owner_name IS NULL")
    campaign_columns = {row[1] for row in db.execute("PRAGMA table_info(campaigns)").fetchall()}
    if "created_by" not in campaign_columns:
        db.execute("ALTER TABLE campaigns ADD COLUMN created_by INTEGER")
    db.execute(
        "INSERT OR IGNORE INTO owner_config(key,value) VALUES('owner_id',?)",
        (str(OWNER_ID),)
    )
    owner_row = db.execute("SELECT value FROM owner_config WHERE key='owner_id'").fetchone()
    if owner_row and str(owner_row["value"]).isdigit():
        OWNER_ID = int(owner_row["value"])
    db.commit()

def is_owner(user_id: int) -> bool:
    return user_id == OWNER_ID

def is_admin(user_id: int) -> bool:
    return is_owner(user_id) or db.execute(
        "SELECT 1 FROM admins WHERE user_id=?", (user_id,)
    ).fetchone() is not None

def can_view_oxygen_stats(user_id: int) -> bool:
    return is_owner(user_id) or (is_admin(user_id) and db.execute(
        "SELECT 1 FROM owner_stats_access WHERE user_id=?", (user_id,)
    ).fetchone() is not None)

def save_user(user):
    if not user:
        return
    db.execute(
        "INSERT INTO users(user_id,username,full_name) VALUES(?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name",
        (user.id, user.username or "", user.full_name)
    )
    db.commit()

def get_setting(chat_id):
    row = db.execute("SELECT * FROM group_settings WHERE chat_id=?", (chat_id,)).fetchone()
    if not row:
        db.execute("INSERT OR IGNORE INTO group_settings(chat_id) VALUES(?)", (chat_id,))
        db.commit()
        row = db.execute("SELECT * FROM group_settings WHERE chat_id=?", (chat_id,)).fetchone()
    return row

def target_from_message(message: Message, args: str):
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user.id, args.strip()
    bits = args.split(maxsplit=1)
    if bits and bits[0].isdigit():
        return int(bits[0]), bits[1] if len(bits) > 1 else ""
    if bits and bits[0].startswith("@"):
        row = db.execute("SELECT user_id FROM users WHERE lower(username)=?", (bits[0][1:].lower(),)).fetchone()
        if row:
            return int(row["user_id"]), bits[1] if len(bits) > 1 else ""
    return None, args.strip()

async def require_group_admin(message: Message, bot: Bot) -> bool:
    if message.chat.type == "private":
        await message.answer("Эта команда работает внутри группы.")
        return False
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    if member.status not in ("administrator", "creator") and not is_admin(message.from_user.id):
        await message.answer("Недостаточно прав.")
        return False
    return True

async def require_bot_admin(message: Message, bot: Bot) -> bool:
    member = await bot.get_chat_member(message.chat.id, (await bot.get_me()).id)
    if member.status not in ("administrator", "creator"):
        await message.answer("Сначала назначь OXYGEN администратором группы и выдай нужные права.")
        return False
    return True

# ===================== START / PROFILE =====================
@dp.message(Command("start"))
async def start(message: Message, command: CommandObject):
    save_user(message.from_user)
    payload = (command.args or "").strip()
    if payload.startswith("chat_"):
        token = payload[5:]
        row = db.execute("SELECT owner_id FROM anon_links WHERE token=?", (token,)).fetchone()
        if not row:
            return await message.answer("Эта ссылка для общения недействительна или устарела.", reply_markup=main_menu_for(message.from_user.id))
        await connect_anonymous(message, int(row["owner_id"]))
        return
    await message.answer(
        "╔════════════════════╗\n        ◆ O X Y G E N\n╚════════════════════╝\n\nПлатформа управления Telegram-сообществами.\n"
        "Пользовательские функции доступны через меню. Административные инструменты открываются отдельно по правам.",
        reply_markup=main_menu_for(message.from_user.id)
    )

@dp.message(Command("myid"))
async def myid(message: Message):
    await message.answer(f"Твой Telegram ID: {message.from_user.id}")

@dp.message(Command("profile"))
@dp.message(F.text == "👤 Профиль")
async def profile(message: Message):
    save_user(message.from_user)
    uid = message.from_user.id
    rank = "👑 Владелец OXYGEN" if is_owner(uid) else ("🛡 Администратор OXYGEN" if is_admin(uid) else "Участник")
    row = db.execute("SELECT amount FROM gold WHERE user_id=?", (uid,)).fetchone()
    balance = row["amount"] if row else 0
    bought = db.execute("SELECT COALESCE(SUM(amount),0) n FROM gold_orders WHERE buyer_id=? AND status IN ('accepted','completed')", (uid,)).fetchone()["n"]
    sold = db.execute("SELECT COALESCE(SUM(amount),0) n FROM gold_orders WHERE seller_id=? AND status IN ('accepted','completed')", (uid,)).fetchone()["n"]
    orders = db.execute("SELECT COUNT(*) n FROM gold_orders WHERE buyer_id=? OR seller_id=?", (uid,uid)).fetchone()["n"]
    reviews = db.execute("SELECT COUNT(*) n, AVG(rating) avg FROM reviews WHERE buyer_id=?", (uid,)).fetchone()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Мои заказы", callback_data="profile:orders")],
        [InlineKeyboardButton(text="⭐ Мои отзывы", callback_data="profile:reviews")],
        [InlineKeyboardButton(text="📊 Моя статистика", callback_data="profile:stats")],
    ])
    await message.answer(
        f"👤 <b>МОЙ ПРОФИЛЬ OXYGEN</b>\n\nИмя: {html.escape(message.from_user.full_name)}\n"
        f"Username: @{html.escape(message.from_user.username or 'не указан')}\nID: <code>{uid}</code>\n"
        f"Статус: {rank}\n💎 Баланс Gold: <b>{balance}</b>\n\n"
        f"📦 Всего заказов: {orders}\n🛒 Куплено Gold: {bought:,}\n💸 Продано Gold: {sold:,}\n"
        f"⭐ Оставлено отзывов: {reviews['n']}", reply_markup=kb, parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("profile:"))
async def profile_sections(callback: CallbackQuery):
    uid = callback.from_user.id
    section = callback.data.split(":",1)[1]
    if section == "orders":
        rows = db.execute("SELECT id,buyer_id,seller_id,amount,status,created_at,price_rub FROM gold_orders WHERE buyer_id=? OR seller_id=? ORDER BY id DESC LIMIT 25",(uid,uid)).fetchall()
        if not rows:
            text = "📦 <b>МОИ ЗАКАЗЫ</b>\n\nЗаказов пока нет."
        else:
            lines=[]
            for r in rows:
                role = "Покупка" if int(r['buyer_id'])==uid else "Продажа"
                lines.append(f"<b>#{r['id']}</b> · {role} · {int(r['amount']):,} Gold\nСтатус: {html.escape(r['status'])} · {float(r['price_rub'] or 0):.2f} ₽")
            text="📦 <b>МОИ ЗАКАЗЫ</b>\n\n"+"\n\n".join(lines)
    elif section == "reviews":
        rows = db.execute("SELECT r.rating,r.review,r.created_at,s.display_name FROM reviews r LEFT JOIN gold_sellers s ON s.user_id=r.seller_id WHERE r.buyer_id=? ORDER BY r.id DESC LIMIT 20",(uid,)).fetchall()
        text = "⭐ <b>МОИ ОТЗЫВЫ</b>\n\n" + ("\n\n".join(f"{('⭐'*int(r['rating']))} · {html.escape(r['display_name'] or 'Продавец')}\n{html.escape(r['review'] or '')}" for r in rows) if rows else "Ты пока не оставлял отзывы.")
    elif section == "stats":
        bought = db.execute("SELECT COALESCE(SUM(amount),0) n,COUNT(*) c FROM gold_orders WHERE buyer_id=? AND status IN ('accepted','completed')",(uid,)).fetchone()
        sold = db.execute("SELECT COALESCE(SUM(amount),0) n,COUNT(*) c FROM gold_orders WHERE seller_id=? AND status IN ('accepted','completed')",(uid,)).fetchone()
        text=("📊 <b>МОЯ СТАТИСТИКА</b>\n\n"
              f"Куплено: {int(bought['n']):,} Gold · {bought['c']} сделок\n"
              f"Продано: {int(sold['n']):,} Gold · {sold['c']} сделок")
    else:
        return await callback.answer("Раздел не найден",show_alert=True)
    await callback.message.answer(text,parse_mode="HTML")
    await callback.answer()

@dp.message(F.text == "🧾 Мои заказы")
async def my_orders_button(message: Message):
    await profile_sections_from_message(message)

async def profile_sections_from_message(message: Message):
    uid=message.from_user.id
    rows=db.execute("SELECT id,buyer_id,seller_id,amount,status,price_rub FROM gold_orders WHERE buyer_id=? OR seller_id=? ORDER BY id DESC LIMIT 25",(uid,uid)).fetchall()
    if not rows:
        return await message.answer("📦 Заказов пока нет.")
    lines=[]
    for r in rows:
        role="Покупка" if int(r['buyer_id'])==uid else "Продажа"
        lines.append(f"<b>#{r['id']}</b> · {role} · {int(r['amount']):,} Gold\nСтатус: {html.escape(r['status'])} · {float(r['price_rub'] or 0):.2f} ₽")
    await message.answer("📦 <b>МОИ ЗАКАЗЫ</b>\n\n"+"\n\n".join(lines),parse_mode="HTML")

@dp.message(Command("help"))
@dp.message(F.text == "📖 Помощь")
async def help_command(message: Message):
    await message.answer(
        "📖 OXYGEN — команды\n\n"
        "ЛИЧНЫЕ:\n/start — запуск\n/profile — профиль\n/myid — узнать ID\n"
        "/support текст — написать администрации\n"
        "/anon_start — искать случайного собеседника\n/anon_next — следующий\n/anon_stop — завершить\n/anon_link — ссылка для личного анонимного общения\n"
        "/gold — баланс Gold\n/sellers — список продавцов Gold\n"
        "/buygold ID_продавца количество — запросить покупку Gold\n"
        "/review ID 1-5 текст — отзыв продавцу\n"
        "Жалоба на Gold — кнопка «🧾 Сообщить о скаме», затем номер заказа, ник продавца, скриншот и описание.\n"
        "/scam_review — очередь жалоб (администратор); /scam_public — публичный список\n"
        "/emoji_import ссылка_или_имя_набора — получить ID всех эмодзи набора (владелец)\n"
        "/emoji_list — показать сохранённые ID (владелец); можно отправить Premium Emoji боту для распознавания\n"
        "/selleraccept ID_заявки и /sellerdecline ID_заявки — ответ продавца\n\n"
        "ВЛАДЕЛЕЦ: /seller_add ID | имя; /seller_remove ID; /seller_list\n\n"
        "АДМИНИСТРАТОРЫ OXYGEN:\n/addadmin ID — добавить администратора (владелец)\n"
        "/deladmin ID — снять администратора\n/admins — список\n"
        "/gold_add ID количество — начислить Gold\n/setchannel @канал — канал публикаций\n"
        "/publish текст — опубликовать в заданный канал\n/payment — показать реквизиты оплаты\n"
        "/reply ID текст — ответить на обращение\n\n"
        "ГРУППЫ: открой «Управление» → «Мои группы», добавь OXYGEN в группу и назначь администратором.\n\n"
        "КОРОТКИЕ СЛОВА В ГРУППЕ: бан, кик, мут, размут, варн, правила, ссылки вкл, ссылки выкл.\n"
        "КОМАНДЫ ГРУППЫ (боту нужны права администратора):\n"
        "Кнопки: Модерация → Бан/Кик/Мут/Предупреждение → участник → причина.\n"
        "/ban — также доступна команда (ответом на сообщение или с ID)\n"
        "/kick — исключить\n/mute — мут\n/unmute — снять мут\n"
        "/warn — предупреждение\n/warnings — предупреждения участника\n"
        "/rules — показать правила\n/setrules текст — изменить правила\n"
        "/setwelcome текст — приветствие; переменная {имя}\n"
        "/setgoodbye текст — прощание; переменная {имя}\n"
        "/antilink_on и /antilink_off — фильтр ссылок"
    )

@dp.message(F.text == "🧰 Управление")
@dp.message(F.text == "🛠 Управление")
async def management(message: Message):
    text="🧰 <b>УПРАВЛЕНИЕ</b>\n\nОбщие инструменты доступны всем участникам. Административные возможности отображаются отдельно в зависимости от прав."
    await message.answer(text, reply_markup=MANAGEMENT_MENU, parse_mode="HTML")

@dp.message(F.text == "🛡 Инструменты администратора")
async def admin_tools_menu(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Этот раздел доступен только администраторам OXYGEN.",reply_markup=MANAGEMENT_MENU)
    await message.answer("🛡 <b>ИНСТРУМЕНТЫ АДМИНИСТРАТОРА</b>\n\nПроверка жалоб, публикации и служебная статистика.",reply_markup=ADMIN_MENU,parse_mode="HTML")

@dp.message(F.text == "↩️ В управление")
async def back_to_management(message: Message):
    await message.answer("🧰 Управление",reply_markup=MANAGEMENT_MENU)

@dp.message(F.text == "👑 Управление владельца")
async def owner_menu_entry(message: Message):
    if not is_owner(message.from_user.id):
        return await message.answer("Нет доступа.",reply_markup=main_menu_for(message.from_user.id))
    owner_steps.pop(message.from_user.id,None)
    await message.answer("👑 <b>УПРАВЛЕНИЕ ВЛАДЕЛЬЦА</b>\n\nЗдесь находятся выдача прав администратора, разрешение продавать Gold и настройки OXYGEN.",reply_markup=OWNER_MENU,parse_mode="HTML")

@dp.message(F.text == "📋 Проверить жалобы")
async def admin_review_button(message: Message):
    await scam_review(message)


# ===================== FACEIT PLATFORMS =====================
@dp.message(F.text == "🎮 Faceit")
async def faceit_platforms(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💠 Lumo Platform", url="https://lumoplatform.ru/")],
        [InlineKeyboardButton(text="🎯 CF Ranking", url="https://cfranking.tech/app/i/99JPBPFN")],
    ])
    await message.answer(
        "<b>FACEIT · ПЛАТФОРМЫ</b>\n\nВыбери сервис, который хочешь открыть:",
        reply_markup=keyboard, parse_mode="HTML"
    )


# ===================== GROUP CONNECTION & PRIVATE CONTROL PANEL =====================
GROUP_HOME = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="➕ Добавить OXYGEN в группу")],
    [KeyboardButton(text="👥 Мои группы"), KeyboardButton(text="↩️ Главное меню")]
], resize_keyboard=True)

@dp.message(F.text == "👥 Мои группы")
async def my_groups(message: Message, bot: Bot):
    all_rows = db.execute("SELECT chat_id,title FROM managed_groups ORDER BY title COLLATE NOCASE").fetchall()
    rows = []
    for row in all_rows:
        try:
            member = await bot.get_chat_member(int(row["chat_id"]), message.from_user.id)
            if member.status in ("administrator", "creator") or is_admin(message.from_user.id):
                rows.append(row)
        except Exception:
            continue
    if not rows:
        me = await bot.get_me()
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ Добавить в группу", url=f"https://t.me/{me.username}?startgroup=true")]])
        return await message.answer("◆ OXYGEN · ГРУППЫ\n\nПока нет подключённых групп. Добавь бота в свою группу и выдай ему права администратора.", reply_markup=kb)
    buttons = [[InlineKeyboardButton(text=f"👥 {r['title'][:45]}", callback_data=f"grp_select:{r['chat_id']}")] for r in rows]
    buttons.append([InlineKeyboardButton(text="➕ Добавить ещё группу", url=f"https://t.me/{(await bot.get_me()).username}?startgroup=true")])
    await message.answer("◆ OXYGEN · МОИ ГРУППЫ\n\nВыбери группу, которой хочешь управлять:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

@dp.my_chat_member()
async def track_group(event: ChatMemberUpdated, bot: Bot):
    if event.chat.type not in ("group", "supergroup"):
        return
    new_status = event.new_chat_member.status
    if new_status in ("administrator", "member"):
        db.execute("INSERT INTO managed_groups(chat_id,title,added_by,added_at) VALUES(?,?,?,?) ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title", (event.chat.id, event.chat.title or str(event.chat.id), event.from_user.id, datetime.utcnow().isoformat()))
        db.commit()
    elif new_status in ("left", "kicked"):
        db.execute("DELETE FROM managed_groups WHERE chat_id=?", (event.chat.id,)); db.commit()

async def group_control_keyboard(chat_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Обзор", callback_data=f"grp_info:{chat_id}"), InlineKeyboardButton(text="📖 Правила", callback_data=f"grp_rules:{chat_id}")],
        [InlineKeyboardButton(text="🔗 Фильтр ссылок", callback_data=f"grp_links:{chat_id}"), InlineKeyboardButton(text="🛡 Как модерировать", callback_data=f"grp_help:{chat_id}")],
        [InlineKeyboardButton(text="✏️ Изменить правила", callback_data=f"grp_editrules:{chat_id}")]
    ])

async def check_group_control_access(callback: CallbackQuery, bot: Bot, chat_id: int):
    row = db.execute("SELECT 1 FROM managed_groups WHERE chat_id=?", (chat_id,)).fetchone()
    if not row:
        await callback.answer("Группа больше не подключена.", show_alert=True); return False
    try:
        member = await bot.get_chat_member(chat_id, callback.from_user.id)
    except Exception:
        await callback.answer("Не удалось проверить права в группе.", show_alert=True); return False
    if member.status not in ("administrator", "creator") and not is_admin(callback.from_user.id):
        await callback.answer("Управлять группой могут только её администраторы.", show_alert=True); return False
    return True

@dp.callback_query(F.data.startswith("grp_select:"))
async def group_select(callback: CallbackQuery, bot: Bot):
    chat_id = int(callback.data.split(":",1)[1])
    if not await check_group_control_access(callback, bot, chat_id): return
    row = db.execute("SELECT title FROM managed_groups WHERE chat_id=?", (chat_id,)).fetchone()
    await callback.message.answer(f"◆ OXYGEN · УПРАВЛЕНИЕ ГРУППОЙ\n\n{row['title']}\nID: {chat_id}\n\nВыбери нужный инструмент:", reply_markup=await group_control_keyboard(chat_id))
    await callback.answer()

@dp.callback_query(F.data.startswith("grp_help:"))
async def group_help_private(callback: CallbackQuery, bot: Bot):
    chat_id=int(callback.data.split(":",1)[1])
    if not await check_group_control_access(callback,bot,chat_id): return
    await callback.message.answer("🛡 МОДЕРАЦИЯ\n\nВ самой группе отправь короткое слово: бан / кик / мут / размут / варн. Затем ответь на сообщение участника или отправь его ID. Для этих действий OXYGEN должен иметь нужные права администратора.")
    await callback.answer()

@dp.callback_query(F.data.startswith("grp_info:"))
async def group_info(callback: CallbackQuery, bot: Bot):
    chat_id=int(callback.data.split(":",1)[1])
    if not await check_group_control_access(callback,bot,chat_id): return
    st=get_setting(chat_id)
    await callback.message.answer(f"📊 НАСТРОЙКИ ГРУППЫ\n\nФильтр ссылок: {'ВКЛ' if st['antilink'] else 'ВЫКЛ'}\nПравила: {'заданы' if st['rules'] != 'Правила пока не установлены.' else 'не заданы'}")
    await callback.answer()

@dp.callback_query(F.data.startswith("grp_rules:"))
async def group_rules_private(callback: CallbackQuery, bot: Bot):
    chat_id=int(callback.data.split(":",1)[1])
    if not await check_group_control_access(callback,bot,chat_id): return
    await callback.message.answer("📖 ПРАВИЛА ГРУППЫ\n\n"+get_setting(chat_id)["rules"])
    await callback.answer()

@dp.callback_query(F.data.startswith("grp_links:"))
async def group_links_private(callback: CallbackQuery, bot: Bot):
    chat_id=int(callback.data.split(":",1)[1])
    if not await check_group_control_access(callback,bot,chat_id): return
    st=get_setting(chat_id); value=0 if st['antilink'] else 1
    db.execute("UPDATE group_settings SET antilink=? WHERE chat_id=?",(value,chat_id)); db.commit()
    await callback.answer("Фильтр ссылок включён" if value else "Фильтр ссылок выключен",show_alert=True)

@dp.callback_query(F.data.startswith("grp_editrules:"))
async def group_edit_rules_private(callback: CallbackQuery, bot: Bot):
    chat_id=int(callback.data.split(":",1)[1])
    if not await check_group_control_access(callback,bot,chat_id): return
    chat_steps[(chat_id,callback.from_user.id)]="rules"
    await callback.message.answer(f"Отправь новым сообщением правила для группы ID {chat_id}.")
    await callback.answer()

@dp.message(F.chat.type == "private")
async def private_group_setting_input(message: Message):
    if not message.text: raise SkipHandler
    keys=[k for k in chat_steps if k[1]==message.from_user.id]
    if not keys: raise SkipHandler
    chat_id,user_id=keys[-1]
    field=chat_steps.pop((chat_id,user_id))
    if field not in ("rules","welcome","goodbye"): raise SkipHandler
    db.execute(f"UPDATE group_settings SET {field}=? WHERE chat_id=?",(message.text[:3000],chat_id)); db.commit()
    await message.answer("✅ Настройка группы сохранена.")

# ===================== OWNER BUTTON PANEL =====================
@dp.message(Command("owner"))
@dp.message(F.text == "👑 Панель владельца")
async def owner_panel(message: Message):
    if not is_owner(message.from_user.id):
        return await message.answer("Эта панель доступна только владельцу.")
    owner_steps.pop(message.from_user.id, None)
    await message.answer("👑 ПАНЕЛЬ ВЛАДЕЛЬЦА OXYGEN\nВыбери действие кнопкой:", reply_markup=OWNER_MENU)


def resolve_user_id(value: str):
    value = value.strip()
    if value.isdigit():
        return int(value)
    if value.startswith("@"):
        username = value[1:].lower()
        row = db.execute(
            "SELECT user_id FROM users WHERE lower(username)=?", (username,)
        ).fetchone()
        if row:
            return int(row["user_id"])
    return None


@dp.message(F.text.in_({
    "➕ Добавить администратора", "➖ Удалить администратора",
    "🟢 Разрешить продавать Gold", "🔴 Забрать право продажи",
    "💎 Добавить продавца Gold", "🗑 Удалить продавца",
    "📊 Выдать доступ к статистике", "📉 Забрать доступ к статистике",
    "🔁 Передать владельца"
}))
async def owner_start_action(message: Message):
    if not is_owner(message.from_user.id):
        return
    actions = {
        "➕ Добавить администратора": "add_admin",
        "➖ Удалить администратора": "remove_admin",
        "📊 Выдать доступ к статистике": "grant_stats",
        "📉 Забрать доступ к статистике": "revoke_stats",
        "🔁 Передать владельца": "transfer_owner",
        "🟢 Разрешить продавать Gold": "add_seller",
        "🔴 Забрать право продажи": "remove_seller",
        "💎 Добавить продавца Gold": "add_seller",
        "🗑 Удалить продавца": "remove_seller",
    }
    action = actions[message.text]
    owner_steps[message.from_user.id] = {"action": action, "step": "user"}
    if action == "transfer_owner":
        return await message.answer(
            "Отправь @username или числовой Telegram ID нового владельца.\n\n"
            "Важно: новый владелец должен заранее открыть OXYGEN и нажать /start. "
            "Передача завершится только после его личного подтверждения. До этого ты остаёшься владельцем."
        )
    await message.answer(
        "Отправь Telegram @username или числовой ID пользователя.\n\n"
        "Важно: по @username бот сможет найти человека, только если тот раньше запускал OXYGEN. "
        "Если не найден — попроси его нажать /start и используй ID."
    )


@dp.message(F.text == "📋 Список администраторов")
async def owner_admin_list_button(message: Message):
    if not is_owner(message.from_user.id):
        return
    rows = db.execute("SELECT user_id FROM admins ORDER BY user_id").fetchall()
    text = "👑 Владелец: @valve_xd (7942812864)\n\n"
    text += "\n".join(f"🛡 {r['user_id']}" for r in rows) if rows else "Дополнительных администраторов пока нет."
    await message.answer(text, reply_markup=OWNER_MENU)


@dp.message(F.text == "🛍 Список продавцов")
async def owner_seller_list_button(message: Message):
    if not is_owner(message.from_user.id):
        return
    await seller_list(message)


@dp.message(F.text == "↩️ Главное меню")
async def owner_back_button(message: Message):
    owner_steps.pop(message.from_user.id, None)
    await message.answer("Главное меню OXYGEN.", reply_markup=main_menu_for(message.from_user.id))


@dp.callback_query(F.data.startswith("owner_transfer:"))
async def owner_transfer_callback(callback: CallbackQuery):
    global OWNER_ID, OWNER_USERNAME
    action = callback.data.split(":", 1)[1]
    row = db.execute(
        "SELECT old_owner_id,new_owner_id FROM owner_transfer_requests WHERE new_owner_id=?",
        (callback.from_user.id,)
    ).fetchone()
    if not row:
        return await callback.answer("Предложение о передаче владения не найдено или уже истекло.", show_alert=True)

    old_owner_id = int(row["old_owner_id"])
    new_owner_id = int(row["new_owner_id"])

    if action == "decline":
        db.execute("DELETE FROM owner_transfer_requests WHERE new_owner_id=?", (new_owner_id,))
        db.commit()
        try:
            await callback.bot.send_message(old_owner_id, f"Пользователь {new_owner_id} отклонил передачу владения.")
        except Exception:
            pass
        await callback.message.edit_text("Ты отклонил предложение стать владельцем OXYGEN.")
        return await callback.answer("Отклонено")

    if action != "accept":
        return await callback.answer("Неизвестное действие.", show_alert=True)

    if OWNER_ID != old_owner_id:
        db.execute("DELETE FROM owner_transfer_requests WHERE new_owner_id=?", (new_owner_id,))
        db.commit()
        return await callback.answer("Владелец уже изменился. Предложение отменено.", show_alert=True)

    user_row = db.execute("SELECT username FROM users WHERE user_id=?", (new_owner_id,)).fetchone()
    new_username = (user_row["username"] if user_row else "") or ""
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE owner_config SET value=? WHERE key='owner_id'", (str(new_owner_id),))
    db.execute("DELETE FROM admins WHERE user_id IN (?,?)", (old_owner_id, new_owner_id))
    db.execute("DELETE FROM owner_stats_access WHERE user_id IN (?,?)", (old_owner_id, new_owner_id))
    db.execute("DELETE FROM owner_transfer_requests")
    db.commit()

    OWNER_ID = new_owner_id
    OWNER_USERNAME = new_username or str(new_owner_id)
    try:
        await callback.bot.send_message(
            old_owner_id,
            f"Владение OXYGEN передано пользователю {new_owner_id}. Твой статус владельца снят."
        )
    except Exception:
        pass
    await callback.message.edit_text(
        "✅ Теперь ты владелец OXYGEN. У тебя полный доступ к управлению ботом."
    )
    await callback.answer("Владение передано")
    try:
        await callback.bot.send_message(
            new_owner_id,
            "Открой главное меню OXYGEN, чтобы увидеть панель владельца.",
            reply_markup=main_menu_for(new_owner_id)
        )
    except Exception:
        pass


@dp.callback_query(F.data.startswith("seller_method:"))
async def seller_method_callback(callback: CallbackQuery):
    uid=callback.from_user.id
    state=owner_steps.get(uid)
    if not state or state.get('action')!='seller_payment' or state.get('step')!='label':
        return await callback.answer("Сначала начни настройку реквизитов в разделе Gold.",show_alert=True)
    state['label']=callback.data.split(':',1)[1]
    state['step']='details'
    await callback.message.answer(f"Способ выбран: {state['label']}. Теперь отправь платёжные реквизиты или ссылку. Не отправляй PIN, CVV, пароль или код подтверждения.")
    await callback.answer("Выбрано")

@dp.message(F.chat.type == "private")
async def owner_step_input(message: Message):
    uid = message.from_user.id
    state = owner_steps.get(uid)
    if not state or not (is_owner(uid) or state.get("action") in {"seller_payment", "seller_price"} and db.execute("SELECT 1 FROM gold_sellers WHERE user_id=?",(uid,)).fetchone()) or not message.text:
        raise SkipHandler
    value = message.text.strip()
    if value in {"↩️ Главное меню", "➕ Добавить администратора", "➖ Удалить администратора",
                 "💎 Добавить продавца Gold", "🗑 Удалить продавца", "🟢 Разрешить продавать Gold", "🔴 Забрать право продажи", "📋 Список администраторов",
                 "🛍 Список продавцов", "📊 Выдать доступ к статистике", "📉 Забрать доступ к статистике", "🔁 Передать владельца", "➕ Добавить реквизиты", "➖ Удалить реквизиты",
                 "📄 Показать реквизиты", "✏️ Изменить реквизиты", "💳 Управление оплатой",
                 "📊 Статистика OXYGEN", "📣 Публикации и розыгрыши", "📝 Создать пост", "🎁 Создать розыгрыш", "📋 Мои публикации", "↩️ В панель владельца", "🛠 Управление",
                 "🛠 Управление чатами", "🛡 Модерация", "🏆 Tier Ranking", "🕶 Анонимный чат",
                 "📖 Помощь", "👤 Профиль", "🎮 Faceit", "💰 Цена моей Gold", "🟢 Найти собеседника", "⛔ Завершить чат", "⏭ Следующий",
                 "🧰 Управление", "🛡 Инструменты администратора", "👑 Управление владельца", "💎 Gold", "🛒 Купить Gold", "💸 Продать Gold", "🕶 Анонимный чат", "🔎 Найти случайного собеседника",
                 "🔗 Моя ссылка для общения", "✖️ Отменить поиск", "⛔ Завершить диалог",
                 "⏭ Следующий собеседник", "↩️ В главное меню", "💳 Способы оплаты", "🏆 Tier Ranking", "🆘 Поддержка", "💳 Мои реквизиты продавца", "↩️ В управление", "📋 Проверить жалобы", "🧾 Мои заказы"}:
        return
    action = state["action"]

    if action == "add_payment":
        if state["step"] == "payment_label":
            state["label"] = value[:80]
            state["step"] = "payment_details"
            return await message.answer("Теперь отправь реквизиты для получения оплаты. Не отправляй пароли, коды подтверждения или данные для входа.")
        if state["step"] == "payment_details":
            db.execute("INSERT INTO payment_methods(label,details,created_at) VALUES(?,?,?)", (state["label"], value[:1000], datetime.utcnow().isoformat()))
            db.commit(); owner_steps.pop(uid, None)
            return await message.answer("✅ Способ оплаты добавлен.", reply_markup=PAYMENT_MENU)
    if action in {"remove_payment", "change_payment"} and state["step"] == "payment_id":
        if not value.isdigit():
            return await message.answer("Нужен числовой номер реквизитов из списка.")
        row = db.execute("SELECT * FROM payment_methods WHERE id=?", (int(value),)).fetchone()
        if not row:
            owner_steps.pop(uid, None)
            return await message.answer("Не нашёл такой номер.", reply_markup=PAYMENT_MENU)
        if action == "remove_payment":
            db.execute("DELETE FROM payment_methods WHERE id=?", (int(value),)); db.commit(); owner_steps.pop(uid, None)
            return await message.answer("✅ Реквизиты удалены.", reply_markup=PAYMENT_MENU)
        state["payment_id"] = int(value)
        state["old_label"] = row["label"]
        state["step"] = "payment_new_label"
        return await message.answer(f"Текущее название: {row['label']}\nОтправь новое название или точку ., чтобы оставить прежнее.")
    if action == "change_payment" and state["step"] == "payment_new_label":
        state["new_label"] = state.get("old_label", "") if value == "." else value[:80]
        if not state["new_label"]:
            row = db.execute("SELECT label FROM payment_methods WHERE id=?", (state["payment_id"],)).fetchone()
            state["new_label"] = row["label"] if row else "Способ оплаты"
        state["step"] = "payment_new_details"
        return await message.answer("Отправь новые реквизиты для получения оплаты.")
    if action == "change_payment" and state["step"] == "payment_new_details":
        db.execute("UPDATE payment_methods SET label=?,details=? WHERE id=?", (state["new_label"], value[:1000], state["payment_id"]))
        db.commit(); owner_steps.pop(uid, None)
        return await message.answer("✅ Реквизиты обновлены.", reply_markup=PAYMENT_MENU)

    if action == "seller_price":
        try:
            price = float(value.replace(",", "."))
        except ValueError:
            return await message.answer("Введи цену числом, например 57 или 57.50 ₽ за 100 Gold.")
        if not (50 <= price <= 100000):
            return await message.answer("Минимальная цена — 50 ₽ за 100 Gold. Максимум — 100 000 ₽ за 100 Gold.")
        db.execute("UPDATE gold_sellers SET price_per_100=? WHERE user_id=?", (round(price, 2), uid))
        db.commit(); owner_steps.pop(uid, None)
        return await message.answer(f"✅ Цена сохранена: {price:.2f} ₽ за 100 Gold. Стоимость заказа будет рассчитываться автоматически пропорционально количеству.", reply_markup=main_menu_for(message.from_user.id))

    if action == "seller_payment":
        if state["step"] == "account_name":
            account_name = " ".join(value.split())
            if len(account_name) < 2 or len(account_name) > 100 or not any(ch.isalpha() for ch in account_name):
                return await message.answer("Имя обязательно. Введи имя и фамилию получателя так, как они указаны в банке (от 2 до 100 символов). Без имени реквизиты не сохраняются.")
            state["account_name"] = account_name
            state["step"] = "label"
            choices=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Сбербанк",callback_data="seller_method:Sberbank"),InlineKeyboardButton(text="Т-Банк",callback_data="seller_method:T-Bank")],
                [InlineKeyboardButton(text="ВТБ",callback_data="seller_method:VTB"),InlineKeyboardButton(text="Альфа-Банк",callback_data="seller_method:Alfa-Bank")],
                [InlineKeyboardButton(text="Ozon Банк",callback_data="seller_method:Ozon Bank"),InlineKeyboardButton(text="СБП",callback_data="seller_method:СБП")],
                [InlineKeyboardButton(text="Crypto Bot",callback_data="seller_method:Crypto Bot"),InlineKeyboardButton(text="Другой способ",callback_data="seller_method:Другой способ")],
            ])
            return await message.answer("Выбери способ оплаты кнопкой:",reply_markup=choices)
        if state["step"] == "label":
            if not value:
                return await message.answer("Название способа оплаты обязательно. Напиши, например: Ozon Банк, СБП или Crypto Bot.")
            state["label"] = value[:80]
            state["step"] = "details"
            return await message.answer("Теперь отправь номер/реквизиты или полную ссылку оплаты https://… . Не отправляй пароли, коды подтверждения, CVV или данные для входа.")
        if state["step"] == "details":
            details = value.strip()
            if not details:
                return await message.answer("Реквизиты или платёжная ссылка обязательны. Пустое значение сохранить нельзя.")
            if state["label"].lower().startswith("crypto") and not (details.startswith("https://") or details.startswith("http://")):
                return await message.answer("Для Crypto Bot отправь полную ссылку, начинающуюся с https:// .")
            db.execute("INSERT INTO seller_payment_methods(seller_id,label,details,created_at,owner_name) VALUES(?,?,?,?,?)",(uid,state["label"],details[:1000],datetime.utcnow().isoformat(),state["account_name"]))
            db.commit(); owner_steps.pop(uid,None)
            return await message.answer("✅ Реквизиты привязаны. Имя получателя сохранено и будет показано покупателю вместе со способом оплаты.",reply_markup=main_menu_for(message.from_user.id))

    if state["step"] == "user":
        target_id = resolve_user_id(value)
        if target_id is None:
            return await message.answer(
                "Не удалось определить ID по этому username.\n"
                "Попроси пользователя открыть OXYGEN командой /start и отправь его числовой ID."
            )
        if target_id == OWNER_ID:
            owner_steps.pop(uid, None)
            return await message.answer("Это владелец бота — менять его права нельзя.", reply_markup=OWNER_MENU)
        state["target_id"] = target_id

        if action == "transfer_owner":
            if target_id == OWNER_ID:
                owner_steps.pop(uid, None)
                return await message.answer("Этот пользователь уже является владельцем.", reply_markup=OWNER_MENU)
            if not db.execute("SELECT 1 FROM users WHERE user_id=?", (target_id,)).fetchone():
                owner_steps.pop(uid, None)
                return await message.answer(
                    "Пользователь ещё не запускал OXYGEN. Попроси его открыть бота и нажать /start, "
                    "затем повтори передачу по числовому ID.",
                    reply_markup=OWNER_MENU
                )
            db.execute("DELETE FROM owner_transfer_requests WHERE old_owner_id=?", (uid,))
            db.execute(
                "INSERT OR REPLACE INTO owner_transfer_requests(old_owner_id,new_owner_id,created_at) VALUES(?,?,?)",
                (uid, target_id, datetime.utcnow().isoformat())
            )
            db.commit()
            owner_steps.pop(uid, None)
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="👑 Принять владение", callback_data="owner_transfer:accept"),
                InlineKeyboardButton(text="Отклонить", callback_data="owner_transfer:decline")
            ]])
            try:
                await message.bot.send_message(
                    target_id,
                    "👑 Текущий владелец OXYGEN предлагает передать тебе полное владение ботом. "
                    "Если примешь, твой аккаунт получит права владельца, а прежний владелец потеряет статус владельца. "
                    "Подтверждай только если действительно согласен.",
                    reply_markup=keyboard
                )
            except Exception:
                db.execute("DELETE FROM owner_transfer_requests WHERE new_owner_id=?", (target_id,))
                db.commit()
                return await message.answer(
                    "Не удалось отправить предложение. Пользователь должен открыть бота и нажать /start.",
                    reply_markup=OWNER_MENU
                )
            return await message.answer(
                f"Предложение отправлено пользователю {target_id}. Владение перейдёт только после его подтверждения.",
                reply_markup=OWNER_MENU
            )

        if action in {"grant_stats", "revoke_stats"}:
            if not db.execute("SELECT 1 FROM admins WHERE user_id=?", (target_id,)).fetchone():
                owner_steps.pop(uid, None)
                return await message.answer("Доступ к статистике можно выдать только действующему администратору OXYGEN.", reply_markup=OWNER_MENU)
            if action == "grant_stats":
                db.execute("INSERT OR REPLACE INTO owner_stats_access(user_id,granted_by,granted_at) VALUES(?,?,?)", (target_id, OWNER_ID, datetime.utcnow().isoformat()))
                result = "Доступ к статистике OXYGEN выдан администратору."
            else:
                db.execute("DELETE FROM owner_stats_access WHERE user_id=?", (target_id,))
                result = "Доступ к статистике OXYGEN отозван."
            db.commit(); owner_steps.pop(uid, None)
            try:
                await message.bot.send_message(target_id, "📊 Владелец изменил твои права доступа к статистике OXYGEN.")
            except Exception:
                pass
            return await message.answer(f"✅ {result}\nID: {target_id}", reply_markup=OWNER_MENU)

        if action == "add_admin":
            db.execute("INSERT OR REPLACE INTO admins(user_id,added_by) VALUES(?,?)", (target_id, OWNER_ID))
            db.commit()
            owner_steps.pop(uid, None)
            try:
                await message.bot.send_message(target_id, "🛡 Тебя назначили администратором OXYGEN.")
            except Exception:
                pass
            return await message.answer(f"✅ Администратор добавлен.\nID: {target_id}", reply_markup=OWNER_MENU)

        if action == "remove_admin":
            db.execute("DELETE FROM admins WHERE user_id=?", (target_id,))
            db.execute("DELETE FROM owner_stats_access WHERE user_id=?", (target_id,))
            db.commit()
            owner_steps.pop(uid, None)
            return await message.answer(f"✅ Права администратора сняты.\nID: {target_id}", reply_markup=OWNER_MENU)

        if action == "remove_seller":
            db.execute("DELETE FROM seller_payment_methods WHERE seller_id=?", (target_id,))
            db.execute("DELETE FROM gold_sellers WHERE user_id=?", (target_id,))
            db.commit()
            owner_steps.pop(uid, None)
            return await message.answer(f"✅ Продавец удалён.\nID: {target_id}", reply_markup=OWNER_MENU)

        state["step"] = "name"
        return await message.answer(f"Теперь отправь отображаемое имя продавца для ID {target_id}.")

    if state["step"] == "name" and action == "add_seller":
        display_name = value[:80]
        target_id = state["target_id"]
        db.execute(
            "INSERT INTO gold_sellers(user_id,display_name,added_at) VALUES(?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name",
            (target_id, display_name, datetime.utcnow().isoformat())
        )
        db.commit()
        owner_steps.pop(uid, None)
        try:
            await message.bot.send_message(
                target_id,
                "🛍 Ты добавлен продавцом Gold в OXYGEN. Покупательские заявки будут приходить сюда. "
                "Нажми /start, если ещё не запускал бота."
            )
            notified = "Уведомление отправлено."
        except Exception:
            notified = "Уведомление пока не доставлено: продавцу нужно открыть бота и нажать /start."
        return await message.answer(
            f"✅ Продавец добавлен.\nИмя: {display_name}\nID: {target_id}\n{notified}",
            reply_markup=OWNER_MENU
        )



# ===================== CHANNEL POSTS & GIVEAWAYS =====================
PUBLISH_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="📝 Создать пост"), KeyboardButton(text="🎁 Создать розыгрыш")],
    [KeyboardButton(text="📋 Мои публикации"), KeyboardButton(text="↩️ Главное меню")]
], resize_keyboard=True)

def can_manage_publications(uid: int) -> bool:
    # Any OXYGEN user may publish to a channel where they have posting rights.
    return True

@dp.message(F.text == "📣 Публикации и розыгрыши")
async def publication_menu(message: Message):
    if not can_manage_publications(message.from_user.id):
        return await message.answer("Нет доступа.")
    await message.answer("📣 ПУБЛИКАЦИИ OXYGEN\nВыбери, что создать:", reply_markup=PUBLISH_MENU)

@dp.message(F.text.in_({"📝 Создать пост", "🎁 Создать розыгрыш"}))
async def campaign_start(message: Message):
    if not can_manage_publications(message.from_user.id):
        return
    kind = "giveaway" if message.text.startswith("🎁") else "post"
    campaign_steps[message.from_user.id] = {"kind":kind,"step":"channel"}
    await message.answer("Отправь @username канала или числовой ID канала. OXYGEN должен быть администратором с правом публикации.")

@dp.message(F.text == "📋 Мои публикации")
async def campaign_list(message: Message):
    if not can_manage_publications(message.from_user.id): return
    rows = db.execute("SELECT id,kind,title,channel,status FROM campaigns WHERE created_by=? ORDER BY id DESC LIMIT 15", (message.from_user.id,)).fetchall()
    if not rows: return await message.answer("Публикаций пока нет.", reply_markup=PUBLISH_MENU)
    lines=[]
    for r in rows:
        count=db.execute("SELECT COUNT(*) n FROM campaign_entries WHERE campaign_id=?",(r['id'],)).fetchone()['n']
        lines.append(f"#{r['id']} · {'Розыгрыш' if r['kind']=='giveaway' else 'Пост'} · {r['title']} · участников: {count} · {r['status']}")
    await message.answer("📋 ПОСЛЕДНИЕ ПУБЛИКАЦИИ\n\n"+"\n".join(lines), reply_markup=PUBLISH_MENU)

@dp.message(F.chat.type == "private")
async def campaign_step_input(message: Message, bot: Bot):
    uid=message.from_user.id
    st=campaign_steps.get(uid)
    if not st: raise SkipHandler
    if not can_manage_publications(uid):
        campaign_steps.pop(uid,None); return await message.answer("Нет доступа.")
    if st['step'] == 'button_label':
        value=(message.text or '').strip()
        if value == '0':
            st.pop('button_label',None); st.pop('button_url',None)
            return await finish_campaign(message,bot,st)
        st['button_label']=value[:40]; st['step']='button_url'
        return await message.answer("Теперь отправь полную ссылку, начинающуюся с https://")
    if st['step'] == 'button_url':
        value=(message.text or '').strip()
        if not value.startswith('https://'):
            return await message.answer("Нужна полная ссылка, начинающаяся с https://")
        st['button_url']=value[:500]
        return await finish_campaign(message,bot,st)
    if st['step']=="channel":
        channel=(message.text or "").strip()
        if not (channel.startswith('@') or channel.startswith('-100') and channel[1:].isdigit()):
            return await message.answer("Укажи @username канала или ID вида -100…")
        try:
            me=await bot.get_me(); member=await bot.get_chat_member(channel,me.id)
            if member.status not in ("administrator","creator"):
                return await message.answer("Сначала добавь OXYGEN администратором канала с правом публикации.")
            requester=await bot.get_chat_member(channel,uid)
            if requester.status not in ("administrator","creator"):
                return await message.answer("Публиковать можно только в своём канале или канале, где ты сам являешься администратором.")
        except Exception as e:
            return await message.answer("Не удалось проверить канал. Проверь ID/username и права бота.\n"+str(e)[:250])
        st['channel']=channel
        st['step']='title'
        return await message.answer("Напиши короткий заголовок публикации.")
    if st['step']=="title":
        st['title']=(message.text or message.caption or "Публикация")[:150]
        if st['kind']=="giveaway":
            st['step']='prize'
            return await message.answer("Напиши приз и условия розыгрыша (например: 500 Gold, итоги 30 декабря).")
        st['step']='body'
        return await message.answer("Теперь отправь текст поста или фото с подписью. Для обычного поста можно отправить только текст.")
    if st['step']=="prize":
        st['prize']=(message.text or "")[:500]
        st['step']='required'
        return await message.answer("Перечисли обязательные каналы через пробел или запятую (например @channel1, @channel2). Если подписка не нужна — отправь 0.")
    if st['step']=="required":
        raw=(message.text or "0").replace(',',' ').split()
        channels=[] if raw==['0'] else raw
        if any(not x.startswith('@') for x in channels):
            return await message.answer("Каждый обязательный канал укажи как @username. Или отправь 0.")
        st['required']=channels
        st['step']='body'
        return await message.answer("Отправь текст розыгрыша (или фото с подписью). В публикации появится кнопка «Участвовать».")
    if st['step']=='body':
        body=message.text or message.caption or ''
        if not body and not message.photo:
            return await message.answer("Отправь текст или фото с подписью.")
        if message.photo:
            st['photo']=message.photo[-1].file_id
        st['body']=body[:3900]
        if st['kind']=='post':
            st['step']='button_label'
            return await message.answer("Хочешь добавить кнопку-ссылку под постом? Напиши её название. Если не нужна — отправь 0.")
        await finish_campaign(message, bot, st)

async def finish_campaign(message: Message, bot: Bot, st: dict):
        uid=message.from_user.id
        if st['kind']=='giveaway':
            title=f"🎁 {st['title']}\n\n{st.get('prize','')}\n\n{st['body']}"
        else:
            title=f"{st['title']}\n\n{st['body']}"
        cur=db.execute("INSERT INTO campaigns(kind,channel,title,body,prize,required_channels,created_at,created_by) VALUES(?,?,?,?,?,?,?,?)",
            (st['kind'],st['channel'],st['title'],st['body'],st.get('prize',''),' '.join(st.get('required',[])),datetime.utcnow().isoformat(),uid))
        cid=cur.lastrowid; db.commit()
        if st['kind']=='giveaway':
            kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎉 Участвовать",callback_data=f"giveaway:{cid}")]])
        elif st.get('button_label') and st.get('button_url'):
            kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=st['button_label'],url=st['button_url'])]])
        else:
            kb=None
        try:
            if st.get('photo'):
                await bot.send_photo(st['channel'],st['photo'],caption=title[:1024],reply_markup=kb)
            else:
                await bot.send_message(st['channel'],title,reply_markup=kb)
            campaign_steps.pop(uid,None)
            return await message.answer(f"✅ Опубликовано в {st['channel']}! ID публикации: #{cid}",reply_markup=PUBLISH_MENU)
        except Exception as e:
            db.execute("UPDATE campaigns SET status='failed' WHERE id=?",(cid,)); db.commit()
            campaign_steps.pop(uid,None)
            return await message.answer("Не удалось опубликовать. Проверь права бота в канале.\n"+str(e)[:300],reply_markup=PUBLISH_MENU)

@dp.message(F.chat.type == "private")
async def campaign_button_steps(message: Message, bot: Bot):
    st=campaign_steps.get(message.from_user.id)
    if not st or st.get('step') not in {'button_label','button_url'}:
        raise SkipHandler
    value=(message.text or '').strip()
    if st['step']=='button_label':
        if value=='0':
            st.pop('button_label',None); st.pop('button_url',None)
            await finish_campaign(message,bot,st)
            return
        st['button_label']=value[:40]
        st['step']='button_url'
        return await message.answer("Теперь отправь полную ссылку, начинающуюся с https://")
    if not value.startswith('https://'):
        return await message.answer("Нужна полная ссылка, начинающаяся с https://")
    st['button_url']=value[:500]
    await finish_campaign(message,bot,st)

@dp.callback_query(F.data.startswith("giveaway:"))
async def giveaway_join(callback: CallbackQuery, bot: Bot):
    try: cid=int(callback.data.split(':',1)[1])
    except Exception: return await callback.answer("Некорректный розыгрыш.",show_alert=True)
    row=db.execute("SELECT * FROM campaigns WHERE id=? AND kind='giveaway' AND status='active'",(cid,)).fetchone()
    if not row: return await callback.answer("Розыгрыш уже недоступен.",show_alert=True)
    required=row['required_channels'].split() if row['required_channels'] else []
    missing=[]
    for ch in required:
        try:
            member=await bot.get_chat_member(ch,callback.from_user.id)
            if member.status not in ("member","administrator","creator"):
                missing.append(ch)
        except Exception:
            missing.append(ch)
    if missing:
        links="\n".join(missing)
        return await callback.answer("Сначала подпишись на обязательные каналы: "+links,show_alert=True)
    try:
        db.execute("INSERT INTO campaign_entries(campaign_id,user_id,created_at) VALUES(?,?,?)",(cid,callback.from_user.id,datetime.utcnow().isoformat()))
        db.commit()
    except sqlite3.IntegrityError:
        return await callback.answer("Ты уже участвуешь!",show_alert=True)
    await callback.answer("✅ Подписки проверены. Ты участвуешь!",show_alert=True)
    try: await bot.send_message(callback.from_user.id,f"✅ Ты участвуешь в розыгрыше «{row['title']}».")
    except Exception: pass


@dp.message(F.text == "📊 Статистика OXYGEN")
async def owner_stats(message: Message):
    if not can_view_oxygen_stats(message.from_user.id):
        return await message.answer("⛔ Статистика OXYGEN доступна владельцу и только тем администраторам, которым владелец отдельно выдал это право.")
    users = db.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
    admins = db.execute("SELECT COUNT(*) n FROM admins").fetchone()["n"]
    sellers = db.execute("SELECT COUNT(*) n FROM gold_sellers").fetchone()["n"]
    orders = db.execute("SELECT COUNT(*) n FROM gold_orders").fetchone()["n"]
    reviews = db.execute("SELECT COUNT(*) n FROM reviews").fetchone()["n"]
    tickets = db.execute("SELECT COUNT(*) n FROM tickets WHERE status='open'").fetchone()["n"]
    await message.answer(f"📊 OXYGEN\nПользователи: {users}\nАдминистраторы: {admins}\nПродавцы Gold: {sellers}\nЗаявки Gold: {orders}\nОтзывы: {reviews}\nОткрытые обращения: {tickets}", reply_markup=OWNER_MENU)


# ===================== OXYGEN ADMIN =====================
@dp.message(Command("addadmin"))
async def add_admin(message: Message, command: CommandObject):
    if not is_owner(message.from_user.id):
        return await message.answer("Добавлять администраторов может только владелец.")
    arg = (command.args or "").strip()
    if not arg.isdigit():
        return await message.answer("Формат: /addadmin 123456789")
    uid = int(arg)
    if uid == OWNER_ID:
        return await message.answer("Владелец уже имеет полный доступ.")
    db.execute("INSERT OR REPLACE INTO admins(user_id,added_by) VALUES(?,?)", (uid, OWNER_ID))
    db.commit()
    await message.answer(f"🛡 Пользователь {uid} добавлен в администраторы OXYGEN.")

@dp.message(Command("deladmin"))
async def del_admin(message: Message, command: CommandObject):
    if not is_owner(message.from_user.id):
        return await message.answer("Снимать администраторов может только владелец.")
    arg = (command.args or "").strip()
    if not arg.isdigit():
        return await message.answer("Формат: /deladmin 123456789")
    uid = int(arg)
    db.execute("DELETE FROM admins WHERE user_id=?", (uid,))
    db.execute("DELETE FROM owner_stats_access WHERE user_id=?", (uid,))
    db.commit()
    await message.answer(f"Права администратора у {uid} сняты.")

@dp.message(Command("admins"))
async def list_admins(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Нет доступа.")
    rows = db.execute("SELECT user_id FROM admins ORDER BY user_id").fetchall()
    lines = [f"• {OWNER_USERNAME} — владелец ({OWNER_ID})"]
    lines += [f"• {r['user_id']}" for r in rows]
    await message.answer("🛡 Администраторы OXYGEN:\n" + "\n".join(lines))

@dp.message(Command("gold"))
async def gold_balance(message: Message):
    row = db.execute("SELECT amount FROM gold WHERE user_id=?", (message.from_user.id,)).fetchone()
    await message.answer(f"💎 Твой баланс: {row['amount'] if row else 0} Gold")

@dp.message(Command("gold_add"))
async def gold_add(message: Message, command: CommandObject):
    if not is_owner(message.from_user.id):
        return await message.answer("Команда доступна только владельцу.")
    parts = (command.args or "").split()
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return await message.answer("Формат: /gold_add ID количество")
    uid, amount = map(int, parts)
    if amount <= 0:
        return await message.answer("Количество должно быть больше нуля.")
    db.execute("INSERT INTO gold(user_id,amount) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET amount=amount+excluded.amount", (uid, amount))
    db.commit()
    await message.answer(f"Начислено {amount} Gold пользователю {uid}.")


# ===================== OXYGEN GOLD SELLERS =====================
@dp.message(Command("seller_add"))
async def seller_add(message: Message, command: CommandObject):
    if not is_owner(message.from_user.id):
        return await message.answer("Добавлять продавцов Gold может только владелец.")
    raw = (command.args or "").strip()
    if "|" not in raw:
        return await message.answer("Формат: /seller_add ID_продавца | Имя продавца")
    left, display_name = raw.split("|", 1)
    if not left.strip().isdigit() or not display_name.strip():
        return await message.answer("Укажи числовой Telegram ID и имя продавца.")
    seller_id = int(left.strip())
    display_name = display_name.strip()[:80]
    if seller_id == OWNER_ID:
        return await message.answer("Владелец не добавляется в список продавцов.")
    db.execute(
        "INSERT INTO gold_sellers(user_id,display_name,added_at) VALUES(?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name",
        (seller_id, display_name, datetime.utcnow().isoformat())
    )
    db.commit()
    await message.answer(
        f"✅ Продавец добавлен.\nИмя: {display_name}\nID: {seller_id}\n"
        "Покупатели смогут отправлять ему запросы через /buygold."
    )
    try:
        await message.bot.send_message(
            seller_id,
            "🛍 Ты добавлен продавцом Gold в OXYGEN. "
            "Покупательские запросы будут приходить сюда. "
            "Используй /selleraccept ID_заявки или /sellerdecline ID_заявки."
        )
    except Exception:
        await message.answer(
            "ℹ️ Продавец пока не получил уведомление. Попроси его открыть бота и нажать /start."
        )


@dp.message(Command("seller_remove"))
async def seller_remove(message: Message, command: CommandObject):
    if not is_owner(message.from_user.id):
        return await message.answer("Удалять продавцов может только владелец.")
    arg = (command.args or "").strip()
    if not arg.isdigit():
        return await message.answer("Формат: /seller_remove ID")
    seller_id = int(arg)
    db.execute("DELETE FROM gold_sellers WHERE user_id=?", (seller_id,))
    db.commit()
    await message.answer(f"Продавец {seller_id} удалён из списка OXYGEN GOLD.")


@dp.message(F.text == "💎 Gold")
async def gold_section(message: Message):
    await message.answer("💎 <b>OXYGEN GOLD</b>\n\nЗдесь можно купить Gold, оформить продажу, задать свой тариф и добавить платёжные реквизиты продавца.",reply_markup=GOLD_MENU,parse_mode="HTML")

@dp.message(F.text == "🛒 Купить Gold")
async def buy_gold_menu(message: Message):
    keyboard=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛡 Надёжные продавцы",callback_data="seller_sort:reliable")],
        [InlineKeyboardButton(text="💸 Самая дешёвая Gold",callback_data="seller_sort:cheap")],
        [InlineKeyboardButton(text="💎 Самая дорогая Gold",callback_data="seller_sort:expensive")],
    ])
    await message.answer("🛒 <b>ПОКУПКА GOLD</b>\n\nСначала выбери, каких продавцов показать. Способы оплаты появятся после выбора конкретного продавца.",reply_markup=keyboard,parse_mode="HTML")

@dp.message(F.text == "💸 Продать Gold")
async def sell_gold_menu(message: Message):
    uid=message.from_user.id
    seller=db.execute("SELECT price_per_100 FROM gold_sellers WHERE user_id=?",(uid,)).fetchone()
    if not seller:
        return await message.answer("Пока у тебя нет разрешения продавать Gold. Владелец OXYGEN может выдать его через панель владельца.",reply_markup=GOLD_MENU)
    kb=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Изменить цену за 100 Gold",callback_data="gold:set_price")],
        [InlineKeyboardButton(text="💳 Настроить реквизиты",callback_data="gold:set_payment")],
        [InlineKeyboardButton(text="📄 Мои реквизиты",callback_data="gold:show_payment")],
    ])
    await message.answer(f"💸 <b>ПРОДАЖА GOLD</b>\n\nТекущая цена: <b>{float(seller['price_per_100'] or 50):.2f} ₽ за 100 Gold</b>\nНастрой тариф и реквизиты, которые будут показаны покупателю при выборе тебя.",reply_markup=kb,parse_mode="HTML")

@dp.callback_query(F.data.startswith("gold:"))
async def gold_seller_settings(callback: CallbackQuery):
    uid=callback.from_user.id
    if not db.execute("SELECT 1 FROM gold_sellers WHERE user_id=?",(uid,)).fetchone():
        return await callback.answer("Эта функция доступна только продавцам Gold.",show_alert=True)
    action=callback.data.split(":",1)[1]
    if action=="set_price":
        owner_steps[uid]={"action":"seller_price","step":"price"}
        await callback.message.answer("Введи цену за 100 Gold. Минимум — 50 ₽. Например: 57 или 57.50.")
    elif action=="set_payment":
        owner_steps[uid]={"action":"seller_payment","step":"account_name"}
        await callback.message.answer("🔐 Сначала введи имя и фамилию получателя платежа. Без имени реквизиты не сохраняются. Не отправляй PIN, CVV, пароли или SMS-коды.")
    elif action=="show_payment":
        rows=db.execute("SELECT id,label,owner_name,details FROM seller_payment_methods WHERE seller_id=? AND active=1 ORDER BY id",(uid,)).fetchall()
        if not rows:
            await callback.message.answer("Реквизиты ещё не добавлены.")
        else:
            body="\n\n".join(f"#{r['id']} · {html.escape(r['label'])}\nПолучатель: {html.escape(r['owner_name'])}\n{html.escape(r['details'])}" for r in rows)
            await callback.message.answer("💳 <b>МОИ РЕКВИЗИТЫ</b>\n\n"+body,parse_mode="HTML")
    await callback.answer()

@dp.message(Command("seller_list"))
@dp.message(Command("sellers"))
@dp.message(F.text == "🏆 Tier Ranking")
async def seller_list(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💸 Самые дешёвые", callback_data="seller_sort:cheap")],
        [InlineKeyboardButton(text="💎 Самые дорогие", callback_data="seller_sort:expensive")],
        [InlineKeyboardButton(text="🛡 Самые надёжные", callback_data="seller_sort:reliable")],
    ])
    await message.answer("<b>OXYGEN GOLD · РЕЙТИНГИ ПРОДАВЦОВ</b>\n\nВыбери сортировку. Цена указана за 100 Gold, итоговая стоимость рассчитывается автоматически.", reply_markup=keyboard, parse_mode="HTML")

@dp.callback_query(F.data.startswith("seller_sort:"))
async def seller_sort_callback(callback: CallbackQuery):
    sort = callback.data.split(":", 1)[1]
    order_by = {
        "cheap": "s.price_per_100 ASC, average_rating DESC, review_count DESC",
        "expensive": "s.price_per_100 DESC, average_rating DESC, review_count DESC",
        "reliable": "(average_rating IS NULL) ASC, average_rating DESC, review_count DESC, accepted_orders DESC",
    }.get(sort)
    if not order_by:
        return await callback.answer("Неизвестная сортировка", show_alert=True)
    rows = db.execute(f"""SELECT s.user_id,s.display_name,s.price_per_100,
        COUNT(DISTINCT r.id) AS review_count, AVG(r.rating) AS average_rating,
        COUNT(DISTINCT CASE WHEN o.status IN ('accepted','completed') THEN o.id END) AS accepted_orders
        FROM gold_sellers s LEFT JOIN reviews r ON r.seller_id=s.user_id
        LEFT JOIN gold_orders o ON o.seller_id=s.user_id
        GROUP BY s.user_id,s.display_name,s.price_per_100 ORDER BY {order_by} LIMIT 30""").fetchall()
    if not rows:
        await callback.answer("Пока продавцов нет", show_alert=True); return
    titles = {"cheap":"💸 САМЫЕ ДЕШЁВЫЕ", "expensive":"💎 САМЫЕ ДОРОГИЕ", "reliable":"🛡 САМЫЕ НАДЁЖНЫЕ"}
    buttons=[]
    lines=[]
    for i,row in enumerate(rows,1):
        avg=row["average_rating"]
        rating=f"⭐ {avg:.1f}/5 ({row['review_count']})" if avg is not None else "☆ Нет отзывов"
        price=float(row["price_per_100"] or 50)
        lines.append(f"{i}. <b>{html.escape(row['display_name'])}</b>\n   {price:.2f} ₽ / 100 Gold · {rating} · сделок принято: {row['accepted_orders']}")
        buttons.append([InlineKeyboardButton(text=f"Выбрать · {row['display_name'][:24]} · {price:.2f} ₽", callback_data=f"seller_buy:{row['user_id']}")])
    await callback.message.edit_text(f"<b>{titles[sort]}</b>\n\n"+"\n\n".join(lines)+"\n\nНадёжность — ориентировочная оценка по отзывам и истории принятых заказов, не гарантия сделки.", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")
    await callback.answer()

@dp.message(F.text == "💰 Цена моей Gold")
async def seller_price_start(message: Message):
    uid=message.from_user.id
    seller=db.execute("SELECT price_per_100 FROM gold_sellers WHERE user_id=?",(uid,)).fetchone()
    if not seller:
        return await message.answer("Настраивать цену могут только зарегистрированные продавцы Gold.")
    owner_steps[uid]={"action":"seller_price","step":"price"}
    await message.answer(f"💰 Текущая цена: {float(seller['price_per_100'] or 50):.2f} ₽ за 100 Gold.\n\nВведи новую цену за 100 Gold. Минимум — 50 ₽. Например: 57 или 57.50.")

async def create_gold_order(bot: Bot, buyer, seller_id: int, amount: int, payment_method_id: int | None = None):
    seller = db.execute("SELECT display_name,price_per_100 FROM gold_sellers WHERE user_id=?", (seller_id,)).fetchone()
    if not seller:
        return False, "Продавец больше не зарегистрирован. Открой раздел Gold и выбери другого."
    if seller_id == buyer.id:
        return False, "Нельзя отправить запрос самому себе."
    payment = None
    if payment_method_id is not None:
        payment = db.execute("SELECT label,owner_name FROM seller_payment_methods WHERE id=? AND seller_id=? AND active=1", (payment_method_id,seller_id)).fetchone()
        if not payment:
            return False, "Выбранный способ оплаты больше недоступен. Начни покупку заново."
    unit_price = max(50.0, float(seller["price_per_100"] or 50))
    total_price = round(unit_price * amount / 100.0, 2)
    cur = db.execute(
        "INSERT INTO gold_orders(buyer_id,seller_id,amount,created_at,price_rub,payment_method_id) VALUES(?,?,?,?,?,?)",
        (buyer.id, seller_id, amount, datetime.utcnow().isoformat(), total_price, payment_method_id)
    )
    db.commit()
    order_id = cur.lastrowid
    buyer_name = html.escape(buyer.full_name or "Покупатель")
    buyer_username = "@" + html.escape(buyer.username) if buyer.username else "не указан"
    payment_text = (f"Способ оплаты: <b>{html.escape(payment['label'])}</b> · получатель: <b>{html.escape(payment['owner_name'])}</b>"
                    if payment else "Способ оплаты: не выбран (заявка создана через старую команду)")
    try:
        await bot.send_message(
            seller_id,
            "<b>НОВЫЙ ЗАПРОС OXYGEN GOLD</b>\n\n"
            f"Заявка: <code>#{order_id}</code>\n"
            f"Покупатель: {buyer_name}\nUsername: {buyer_username}\n"
            f"Количество: <b>{amount:,} Gold</b>\n"
            f"Цена: <b>{total_price:.2f} ₽</b> (тариф {unit_price:.2f} ₽ / 100 Gold)\n"
            f"{payment_text}\n\n"
            f"Принять: <code>/selleraccept {order_id}</code>\n"
            f"Отклонить: <code>/sellerdecline {order_id}</code>",
            parse_mode="HTML"
        )
        return True, f"Запрос <b>#{order_id}</b> отправлен продавцу <b>{html.escape(seller['display_name'])}</b> на <b>{amount:,} Gold</b>.\nСтоимость по его тарифу: <b>{total_price:.2f} ₽</b>.\n\nПроверь условия сделки и не отправляй пароли, коды подтверждения или данные для входа."
    except Exception:
        db.execute("UPDATE gold_orders SET status='seller_unreachable' WHERE id=?", (order_id,))
        db.commit()
        return False, "Не удалось доставить запрос продавцу. Ему нужно открыть OXYGEN и нажать /start."

@dp.message(Command("buygold"))
async def buy_gold_request(message: Message, command: CommandObject):
    if message.chat.type != "private":
        return await message.answer("Открой личный чат с OXYGEN, чтобы выбрать продавца.")
    parts = (command.args or "").split()
    if not parts:
        return await seller_list(message)
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return await message.answer("Формат: /buygold ID_продавца количество. Или просто /buygold, чтобы открыть список продавцов.")
    seller_id, amount = map(int, parts)
    if amount < 100 or amount > 100000:
        return await message.answer("Количество должно быть от 100 до 100 000 Gold.")
    ok, result = await create_gold_order(message.bot, message.from_user, seller_id, amount)
    await message.answer(result, parse_mode="HTML" if "<b>" in result else None)

@dp.callback_query(F.data.startswith("seller_buy:"))
async def seller_buy_select(callback: CallbackQuery):
    try:
        seller_id=int(callback.data.split(":",1)[1])
    except Exception:
        return await callback.answer("Некорректный продавец.",show_alert=True)
    seller=db.execute("SELECT display_name,price_per_100 FROM gold_sellers WHERE user_id=?",(seller_id,)).fetchone()
    if not seller:
        return await callback.answer("Продавец больше не зарегистрирован.",show_alert=True)
    if seller_id==callback.from_user.id:
        return await callback.answer("Нельзя выбрать себя.",show_alert=True)
    methods=db.execute("SELECT id,label,owner_name FROM seller_payment_methods WHERE seller_id=? AND active=1 AND owner_name<>'' ORDER BY id",(seller_id,)).fetchall()
    if not methods:
        return await callback.answer("У этого продавца пока нет настроенных способов оплаты.",show_alert=True)
    buttons=[[InlineKeyboardButton(text=f"{m['label']} · {m['owner_name'][:18]}",callback_data=f"seller_pay:{seller_id}:{m['id']}")] for m in methods]
    await callback.message.answer(
        f"<b>ВЫБОР ОПЛАТЫ</b>\n\nПродавец: <b>{html.escape(seller['display_name'])}</b>\n"
        f"Цена: {float(seller['price_per_100'] or 50):.2f} ₽ за 100 Gold\n\n"
        "Выбери один из способов оплаты, добавленных самим продавцом:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data.startswith("seller_pay:"))
async def seller_payment_choose(callback: CallbackQuery):
    try:
        _,seller_raw,method_raw=callback.data.split(":",2)
        seller_id,method_id=int(seller_raw),int(method_raw)
    except Exception:
        return await callback.answer("Некорректный способ оплаты.",show_alert=True)
    method=db.execute("SELECT label,details,owner_name FROM seller_payment_methods WHERE id=? AND seller_id=? AND active=1",(method_id,seller_id)).fetchone()
    seller=db.execute("SELECT display_name,price_per_100 FROM gold_sellers WHERE user_id=?",(seller_id,)).fetchone()
    if not method or not seller:
        return await callback.answer("Реквизиты больше недоступны.",show_alert=True)
    buyer_steps[callback.from_user.id]={"seller_id":seller_id,"payment_method_id":method_id}
    await callback.message.answer(
        f"💳 <b>РЕКВИЗИТЫ ПРОДАВЦА</b>\n\nПродавец: <b>{html.escape(seller['display_name'])}</b>\n"
        f"Способ: <b>{html.escape(method['label'])}</b>\nПолучатель: <b>{html.escape(method['owner_name'])}</b>\n"
        f"Реквизиты: <code>{html.escape(method['details'])}</code>\n\n"
        "Проверь получателя и не отправляй PIN, CVV, пароли или коды подтверждения.\n"
        "Теперь отправь количество Gold (от 100 до 100 000).",
        parse_mode="HTML")
    await callback.answer()

@dp.message(F.chat.type == "private")
async def buyer_amount_input(message: Message, bot: Bot):
    state = buyer_steps.get(message.from_user.id)
    if not state:
        raise SkipHandler
    if not message.text:
        return await message.answer("Отправь количество Gold обычным текстом или /cancel для отмены.")
    value = message.text.strip()
    if value == "/cancel":
        buyer_steps.pop(message.from_user.id, None)
        try: await bot.delete_message(message.chat.id, state.get("prompt_message_id"))
        except Exception: pass
        try: await message.delete()
        except Exception: pass
        return await message.answer("Выбор продавца отменён.", reply_markup=main_menu_for(message.from_user.id))
    if not value.isdigit() or not 100 <= int(value) <= 100000:
        return await message.answer("Введи целое число от 100 до 100 000 Gold.")
    seller_id = state["seller_id"]
    payment_method_id = state.get("payment_method_id")
    buyer_steps.pop(message.from_user.id, None)
    try: await bot.delete_message(message.chat.id, state.get("prompt_message_id"))
    except Exception: pass
    try: await message.delete()
    except Exception: pass
    ok, result = await create_gold_order(bot, message.from_user, seller_id, int(value), payment_method_id)
    await bot.send_message(message.chat.id, result, parse_mode="HTML" if "<b>" in result else None, reply_markup=main_menu_for(message.from_user.id))

async def seller_order_decision(message: Message, command: CommandObject, decision: str):
    value = (command.args or "").strip()
    if not value.isdigit():
        return await message.answer("Формат: /selleraccept НОМЕР_ЗАЯВКИ или /sellerdecline НОМЕР_ЗАЯВКИ")
    order_id = int(value)
    order = db.execute("SELECT * FROM gold_orders WHERE id=?", (order_id,)).fetchone()
    if not order or int(order["seller_id"]) != message.from_user.id:
        return await message.answer("Заявка не найдена или она адресована другому продавцу.")
    if order["status"] != "pending":
        return await message.answer("Эта заявка уже обработана.")
    db.execute("UPDATE gold_orders SET status=? WHERE id=?", (decision, order_id))
    db.commit()
    buyer_text = "Продавец принял запрос. Обсуди детали сделки напрямую и сохраняй подтверждения." if decision == "accepted" else "Продавец отклонил запрос. Можешь выбрать другого продавца через /buygold."
    try:
        await message.bot.send_message(int(order["buyer_id"]), f"<b>ЗАПРОС GOLD #{order_id}</b>\n{buyer_text}", parse_mode="HTML")
    except Exception:
        pass
    await message.answer("Заявка принята." if decision == "accepted" else "Заявка отклонена.")

@dp.message(Command("selleraccept"))
async def seller_accept(message: Message, command: CommandObject):
    await seller_order_decision(message, command, "accepted")


@dp.message(Command("sellerdecline"))
async def seller_decline(message: Message, command: CommandObject):
    await seller_order_decision(message, command, "declined")



# ===================== TELEGRAM CUSTOM EMOJI ID TOOLS =====================
def _utf16_slice(value: str, offset: int, length: int) -> str:
    raw = value.encode("utf-16-le")
    return raw[offset * 2:(offset + length) * 2].decode("utf-16-le", errors="ignore")

@dp.message(F.chat.type == "private")
async def capture_custom_emoji_message(message: Message):
    """Owner can forward/send a message containing custom emoji; reply with exact IDs."""
    if not message.from_user or not is_owner(message.from_user.id):
        raise SkipHandler
    text_value = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []
    custom = [e for e in entities if str(getattr(e.type, "value", e.type)) == "custom_emoji" and getattr(e, "custom_emoji_id", None)]
    if not custom:
        raise SkipHandler
    lines = ["<b>РАСПОЗНАННЫЕ PREMIUM EMOJI</b>", ""]
    for i, entity in enumerate(custom, 1):
        emoji_text = _utf16_slice(text_value, entity.offset, entity.length) or "▫️"
        custom_id = str(entity.custom_emoji_id)
        db.execute(
            "INSERT OR REPLACE INTO custom_emoji(custom_emoji_id,set_name,emoji,file_id,added_at) VALUES(?,?,?,?,?)",
            (custom_id, "received_message", emoji_text, "", datetime.utcnow().isoformat())
        )
        lines.append(f"{i}. {html.escape(emoji_text)}  ·  <code>{html.escape(custom_id)}</code>")
    db.commit()
    await message.answer("\n".join(lines) + "\n\nID сохранены в локальной базе OXYGEN.", parse_mode="HTML")

@dp.message(Command("emoji_import"))
async def emoji_import(message: Message, command: CommandObject):
    if not is_owner(message.from_user.id):
        return await message.answer("Импорт наборов доступен только владельцу OXYGEN.")
    raw = (command.args or "").strip()
    if not raw:
        return await message.answer("Формат: /emoji_import https://t.me/addemoji/emoji_cad0d_by_TgEmodziBot")
    set_name = raw.rstrip("/").split("/")[-1]
    set_name = set_name.split("?")[0]
    try:
        sticker_set = await message.bot.get_sticker_set(set_name)
    except Exception:
        return await message.answer("Telegram не смог открыть набор. Проверь ссылку t.me/addemoji/… и попробуй снова.")
    saved = 0
    lines = [f"<b>{html.escape(sticker_set.title)}</b>", ""]
    for i, sticker in enumerate(sticker_set.stickers, 1):
        custom_id = getattr(sticker, "custom_emoji_id", None)
        if not custom_id:
            continue
        emoji_text = getattr(sticker, "emoji", "") or "▫️"
        db.execute(
            "INSERT OR REPLACE INTO custom_emoji(custom_emoji_id,set_name,emoji,file_id,added_at) VALUES(?,?,?,?,?)",
            (str(custom_id), set_name, emoji_text, sticker.file_id, datetime.utcnow().isoformat())
        )
        saved += 1
        lines.append(f"{saved}. {html.escape(emoji_text)} · <code>{html.escape(str(custom_id))}</code>")
    db.commit()
    if saved == 0:
        return await message.answer("В этом наборе не удалось получить Custom Emoji ID.")
    await message.answer(f"<b>{html.escape(sticker_set.title)}</b>\nИмпортировано эмодзи: <b>{saved}</b>. Список ID:", parse_mode="HTML")
    for offset in range(2, len(lines), 25):
        await message.answer("\n".join(lines[offset:offset + 25]), parse_mode="HTML")

@dp.message(Command("emoji_list"))
async def emoji_list(message: Message):
    if not is_owner(message.from_user.id):
        return await message.answer("Список доступен только владельцу OXYGEN.")
    rows = db.execute("SELECT emoji,custom_emoji_id,set_name FROM custom_emoji ORDER BY set_name, rowid LIMIT 100").fetchall()
    if not rows:
        return await message.answer("Пока нет сохранённых Custom Emoji. Используй /emoji_import ссылку_на_пак или отправь сообщение с Premium Emoji.")
    lines = ["<b>СОХРАНЁННЫЕ CUSTOM EMOJI</b>"]
    for row in rows:
        lines.append(f"{html.escape(row['emoji'] or '▫️')} · <code>{html.escape(row['custom_emoji_id'])}</code> <i>({html.escape(row['set_name'])})</i>")
    await message.answer("\n".join(lines), parse_mode="HTML")

# ===================== GOLD SCAM REPORTS: USER REPORT -> ADMIN REVIEW -> PUBLIC LIST =====================
def _scam_review_keyboard(report_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Подтвердить и опубликовать", callback_data=f"scam_approve:{report_id}"),
        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"scam_reject:{report_id}")
    ]])

@dp.message(Command("scam_report"))
@dp.message(F.text == "🧾 Сообщить о скаме")
async def scam_report(message: Message, command: CommandObject = None):
    if message.chat.type != "private":
        return await message.answer("Подай жалобу в личном чате с OXYGEN.")
    raw=((command.args if command else None) or "").strip()
    if raw:
        return await message.answer("Теперь жалобы оформляются пошагово через кнопки. Нажми «🧾 Сообщить о скаме» ещё раз.")
    user_flows[message.from_user.id]={"type":"scam","step":"order"}
    await message.answer("🚨 <b>ЖАЛОБА НА СДЕЛКУ OXYGEN GOLD</b>\n\nОтправь номер заказа (только цифры). Жалобу можно подать только по заказу, оформленному с твоего аккаунта.",parse_mode="HTML")

@dp.message(F.chat.type == "private")
async def user_flow_input(message: Message, bot: Bot):
    uid=message.from_user.id
    state=user_flows.get(uid)
    if not state:
        raise SkipHandler
    if state.get("type")!="scam":
        raise SkipHandler
    step=state.get("step")
    if step=="order":
        value=(message.text or "").strip()
        if not value.isdigit():
            return await message.answer("Нужен номер заказа цифрами. Например: 125.")
        order_id=int(value)
        order=db.execute("SELECT * FROM gold_orders WHERE id=?",(order_id,)).fetchone()
        if not order or int(order['buyer_id'])!=uid:
            return await message.answer("Не нашёл покупку Gold с таким номером на твоём аккаунте. Проверь номер и попробуй снова.")
        if order['status'] in ('declined','seller_unreachable'):
            user_flows.pop(uid,None)
            return await message.answer("По этому заказу нет принятой сделки. Если нужна помощь, напиши в поддержку.")
        state['order_id']=order_id
        state['seller_id']=int(order['seller_id'])
        seller=db.execute("SELECT username FROM users WHERE user_id=?",(order['seller_id'],)).fetchone()
        state['seller_username']=(seller['username'] if seller and seller['username'] else "")
        state['step']='seller'
        return await message.answer(f"Заказ #{order_id} найден. Теперь отправь @username продавца (или напиши «нет»).\nПодсказка: продавец из заказа — ID {order['seller_id']}.")
    if step=="seller":
        value=(message.text or "").strip()
        if value.lower()!="нет" and not re.fullmatch(r"@?[A-Za-z0-9_]{5,32}",value):
            return await message.answer("Отправь корректный @username или слово «нет».")
        if value.lower()!="нет": state['seller_username']=value.lstrip('@')
        state['step']='photo'
        return await message.answer("Теперь прикрепи скриншот переписки или подтверждения сделки как фотографию. Не добавляй данные карты, CVV, PIN или коды.")
    if step=="photo":
        if not message.photo:
            return await message.answer("Нужен именно скриншот-фотография. Прикрепи изображение к сообщению.")
        state['evidence']=message.photo[-1].file_id
        state['step']='reason'
        return await message.answer("Кратко опиши, что произошло (не менее 12 символов).")
    if step=="reason":
        reason=(message.text or message.caption or "").strip()
        if len(reason)<12:
            return await message.answer("Опиши ситуацию чуть подробнее — минимум 12 символов.")
        order_id=state['order_id']
        order=db.execute("SELECT seller_id FROM gold_orders WHERE id=? AND buyer_id=?",(order_id,uid)).fetchone()
        if not order:
            user_flows.pop(uid,None)
            return await message.answer("Не удалось подтвердить заказ. Начни оформление жалобы заново.")
        seller_id=int(order['seller_id'])
        username=(state.get('seller_username') or '')
        already=db.execute("SELECT id FROM scam_reports WHERE order_id=? AND reported_by=? AND status IN ('pending','approved')",(order_id,uid)).fetchone()
        if already:
            user_flows.pop(uid,None)
            return await message.answer(f"По заказу #{order_id} жалоба уже зарегистрирована: №{already['id']}.")
        cur=db.execute("INSERT INTO scam_reports(target_id,target_username,reason,reported_by,status,created_at,order_id,evidence) VALUES(?,?,?,?,?,?,?,?)",
            (seller_id,username,reason[:650],uid,'pending',datetime.utcnow().isoformat(),order_id,state.get('evidence','')))
        db.commit()
        report_id=cur.lastrowid
        user_flows.pop(uid,None)
        await message.answer(f"✅ Жалоба №{report_id} по заказу #{order_id} отправлена администрации на проверку. Она не станет публичной без одобрения администратора.")
        admins=[int(r['user_id']) for r in db.execute("SELECT user_id FROM admins").fetchall()]
        admins.append(OWNER_ID)
        notice=f"🚨 <b>НОВАЯ ЖАЛОБА #{report_id}</b>\nЗаказ: #{order_id}\nПродавец: @{html.escape(username or 'не указан')} · ID {seller_id}\nПокупатель ID: {uid}\n\n{html.escape(reason[:650])}"
        for admin_id in set(admins):
            try:
                await bot.send_photo(admin_id,state.get('evidence'),caption=notice,parse_mode='HTML',reply_markup=_scam_review_keyboard(report_id))
            except Exception:
                try: await bot.send_message(admin_id,notice,parse_mode='HTML',reply_markup=_scam_review_keyboard(report_id))
                except Exception: pass
        return

@dp.message(Command("scam_review"))
async def scam_review(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Очередь проверки доступна только администраторам OXYGEN.")
    rows = db.execute("SELECT * FROM scam_reports WHERE status='pending' AND order_id IS NOT NULL ORDER BY id DESC LIMIT 20").fetchall()
    if not rows:
        return await message.answer("<b>SCAM REVIEW</b>\n\nНовых жалоб на сделки Gold нет.", parse_mode="HTML")
    for row in rows:
        seller = db.execute("SELECT display_name FROM gold_sellers WHERE user_id=?", (row["target_id"],)).fetchone()
        name = seller["display_name"] if seller else ("@" + row["target_username"] if row["target_username"] else str(row["target_id"]))
        text = (f"<b>ЖАЛОБА #{row['id']} · ЗАКАЗ #{row['order_id']}</b>\n"
                f"Продавец: {html.escape(name)} (<code>{row['target_id']}</code>)\n"
                f"Заявитель ID: <code>{row['reported_by']}</code>\n\n{html.escape(row['reason'][:700])}\n"
                f"Доказательство: {'скриншот приложен' if (row['evidence'] or '').startswith('AgAC') else html.escape((row['evidence'] or 'не приложено')[:350])}\n\n"
                "Публикуй только после проверки переписки/факта сделки и доказательств. Доказательства не публикуются для всех.")
        await message.answer(text, reply_markup=_scam_review_keyboard(int(row["id"])), parse_mode="HTML")

@dp.callback_query(F.data.startswith("scam_approve:"))
async def scam_approve(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Нет доступа.", show_alert=True)
    report_id = int(callback.data.split(":", 1)[1])
    cur = db.execute("UPDATE scam_reports SET status='approved',reviewed_by=?,reviewed_at=? WHERE id=? AND status='pending' AND order_id IS NOT NULL",
                     (callback.from_user.id, datetime.utcnow().isoformat(), report_id))
    db.commit()
    if not cur.rowcount:
        return await callback.answer("Жалоба уже обработана или не найдена.", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(f"Жалоба #{report_id} одобрена и добавлена в публичный Scam List.")
    await callback.answer("Опубликовано")

@dp.callback_query(F.data.startswith("scam_reject:"))
async def scam_reject(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("Нет доступа.", show_alert=True)
    report_id = int(callback.data.split(":", 1)[1])
    cur = db.execute("UPDATE scam_reports SET status='rejected',reviewed_by=?,reviewed_at=? WHERE id=? AND status='pending' AND order_id IS NOT NULL",
                     (callback.from_user.id, datetime.utcnow().isoformat(), report_id))
    db.commit()
    if not cur.rowcount:
        return await callback.answer("Жалоба уже обработана или не найдена.", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(f"Жалоба #{report_id} отклонена. В публичный список она не попадёт.")
    await callback.answer("Отклонено")

@dp.message(Command("scam_list"))
@dp.message(F.text == "🚨 Scam List")
async def scam_public_list(message: Message):
    rows = db.execute("SELECT * FROM scam_reports WHERE status='approved' AND order_id IS NOT NULL ORDER BY reviewed_at DESC LIMIT 50").fetchall()
    if not rows:
        return await message.answer("<b>OXYGEN · SCAM LIST</b>\n\nПока нет жалоб, подтверждённых администрацией.", parse_mode="HTML")
    lines = ["<b>OXYGEN · SCAM LIST</b>", "Публичный список касается только проверенных жалоб на сделки OXYGEN Gold. Запись означает решение модерации OXYGEN, а не судебное установление факта.", ""]
    for row in rows:
        username = "@" + html.escape(row["target_username"]) if row["target_username"] else "username не указан"
        lines.append(f"<b>Заказ #{row['order_id']}</b> · {username} · <code>{row['target_id']}</code>\n{html.escape(row['reason'][:350])}")
    await message.answer("\n\n".join(lines), parse_mode="HTML", disable_web_page_preview=True)

# ===================== OWNER PAYMENT MANAGEMENT =====================
@dp.message(F.text == "💳 Управление оплатой")
async def payment_panel(message: Message):
    if not is_owner(message.from_user.id):
        return
    rows = db.execute("SELECT id,label,details FROM payment_methods WHERE active=1 ORDER BY id").fetchall()
    body = "\n\n".join(f"#{r['id']} · {r['label']}\n{r['details']}" for r in rows) or "Реквизиты пока не добавлены."
    await message.answer("💳 СПОСОБЫ ОПЛАТЫ\n\n" + body + "\n\nЧтобы добавить — нажми «➕ Добавить реквизиты». Для удаления — «➖ Удалить реквизиты».", reply_markup=PAYMENT_MENU)

PAYMENT_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="➕ Добавить реквизиты"), KeyboardButton(text="✏️ Изменить реквизиты")],
    [KeyboardButton(text="➖ Удалить реквизиты"), KeyboardButton(text="📄 Показать реквизиты")],
    [KeyboardButton(text="➕ Мои реквизиты продавца"), KeyboardButton(text="🔗 Моя ссылка оплаты")],
    [KeyboardButton(text="↩️ В панель владельца")]
], resize_keyboard=True)


@dp.message(F.text.in_({"➕ Мои реквизиты продавца", "💳 Мои реквизиты продавца", "🔗 Моя ссылка оплаты"}))
async def seller_payment_start(message: Message):
    uid=message.from_user.id
    if not db.execute("SELECT 1 FROM gold_sellers WHERE user_id=?",(uid,)).fetchone():
        return await message.answer("Эта функция доступна только зарегистрированным продавцам Gold.")
    owner_steps[uid]={"action":"seller_payment","step":"account_name"}
    await message.answer("🔐 ПРИВЯЗКА РЕКВИЗИТОВ ПРОДАВЦА\n\nСначала обязательно укажи имя и фамилию получателя так, как они указаны в банке или платёжном сервисе.\n\nБез имени реквизиты не будут сохранены и не появятся у покупателей. Не отправляй пароли, CVV или коды подтверждения.")

@dp.message(F.text.in_({"➕ Добавить реквизиты", "➖ Удалить реквизиты", "✏️ Изменить реквизиты"}))
async def payment_action_start(message: Message):
    if not is_owner(message.from_user.id):
        return
    if message.text.startswith("➕"):
        owner_steps[message.from_user.id] = {"action":"add_payment", "step":"payment_label"}
        await message.answer("Напиши название способа оплаты, например: Сбербанк, Т-Банк, USDT TRC20.")
    elif message.text.startswith("✏️"):
        owner_steps[message.from_user.id] = {"action":"change_payment", "step":"payment_id"}
        await message.answer("Отправь номер способа оплаты из списка, который нужно изменить.")
    else:
        owner_steps[message.from_user.id] = {"action":"remove_payment", "step":"payment_id"}
        await message.answer("Отправь номер реквизитов из списка, например 2.")

@dp.message(F.text == "📄 Показать реквизиты")
async def payment_show_button(message: Message):
    await payment_panel(message)

@dp.message(F.text == "↩️ В панель владельца")
async def payment_back_button(message: Message):
    if is_owner(message.from_user.id):
        owner_steps.pop(message.from_user.id, None)
        await message.answer("Панель владельца OXYGEN", reply_markup=OWNER_MENU)

# Add payment steps to the existing owner state machine.

# ===================== CHAT SETTINGS BUTTONS =====================
CHAT_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="📖 Правила"), KeyboardButton(text="✏️ Изменить правила")],
    [KeyboardButton(text="👋 Приветствие"), KeyboardButton(text="🚪 Прощание")],
    [KeyboardButton(text="🔗 Ссылки: вкл/выкл"), KeyboardButton(text="📊 Настройки чата")]
], resize_keyboard=True)

@dp.message(F.text == "🛠 Управление чатами")
async def chats_menu(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Эта функция доступна администраторам OXYGEN.")
    await message.answer("🛠 Управление чатами. Открой меню в нужной группе и выбери настройку.", reply_markup=CHAT_MENU)

@dp.message(F.text == "📖 Правила")
async def rules_button(message: Message):
    if message.chat.type == "private":
        return await message.answer("Открой эту кнопку в нужной группе, чтобы увидеть её правила.")
    await message.answer("📖 ПРАВИЛА ГРУППЫ\n\n" + get_setting(message.chat.id)["rules"])

@dp.message(F.text.in_({"✏️ Изменить правила", "👋 Приветствие", "🚪 Прощание"}))
async def chat_setting_start(message: Message):
    if message.chat.type == "private":
        return await message.answer("Эти настройки нужно менять внутри группы.")
    if not await require_group_admin(message, message.bot):
        return
    field = {"✏️ Изменить правила":"rules", "👋 Приветствие":"welcome", "🚪 Прощание":"goodbye"}[message.text]
    chat_steps[(message.chat.id, message.from_user.id)] = field
    await message.answer("Отправь новый текст. Для приветствия/прощания можно использовать {имя} и {username}.")

@dp.message(F.text == "🔗 Ссылки: вкл/выкл")
async def chat_toggle_links(message: Message, bot: Bot):
    if message.chat.type == "private":
        return await message.answer("Нажми эту кнопку в нужной группе.")
    if not await require_group_admin(message, bot):
        return
    settings = get_setting(message.chat.id)
    value = 0 if settings["antilink"] else 1
    db.execute("UPDATE group_settings SET antilink=? WHERE chat_id=?", (value, message.chat.id)); db.commit()
    await message.answer("🔗 Фильтр ссылок " + ("включён." if value else "выключен."))

@dp.message(F.text == "📊 Настройки чата")
async def chat_settings_status(message: Message):
    if message.chat.type == "private":
        return await message.answer("Открой в группе.")
    st = get_setting(message.chat.id)
    await message.answer(f"📊 Настройки\nСсылки: {'вкл' if st['antilink'] else 'выкл'}\nПравила: {'заданы' if st['rules'] != 'Правила пока не установлены.' else 'не заданы'}")

# ===================== BUTTON MODERATION =====================
MOD_MENU = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="🔨 Бан"), KeyboardButton(text="👢 Кик")],
    [KeyboardButton(text="🔇 Мут"), KeyboardButton(text="🔊 Снять мут")],
    [KeyboardButton(text="⚠️ Предупреждение"), KeyboardButton(text="📋 Предупреждения")],
    [KeyboardButton(text="📖 Правила"), KeyboardButton(text="🛠 Управление чатами")]
], resize_keyboard=True)

@dp.message(F.text == "🛡 Модерация")
async def moderation_menu(message: Message):
    if message.chat.type == "private":
        return await message.answer("Добавь OXYGEN в группу и открой меню модерации там.")
    if not await require_group_admin(message, message.bot):
        return
    await message.answer("🛡 Выбери действие. Можно ответить на сообщение участника или отправить его числовой ID.", reply_markup=MOD_MENU)

@dp.message(F.text.in_({"🔨 Бан", "👢 Кик", "🔇 Мут", "🔊 Снять мут", "⚠️ Предупреждение", "📋 Предупреждения"}))
async def moderation_action_start(message: Message):
    if message.chat.type == "private":
        return await message.answer("Модерация работает в группе.")
    if not await require_group_admin(message, message.bot):
        return
    action = {"🔨 Бан":"ban", "👢 Кик":"kick", "🔇 Мут":"mute", "🔊 Снять мут":"unmute", "⚠️ Предупреждение":"warn", "📋 Предупреждения":"warnings"}[message.text]
    mod_steps[(message.chat.id, message.from_user.id)] = {"action":action, "step":"target"}
    await message.answer("Ответь на сообщение участника этой командой-кнопкой или отправь его числовой Telegram ID.")


# ===================== GROUP MODERATION =====================
@dp.message(Command("ban"))
async def ban_user(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot) or not await require_bot_admin(message, bot):
        return
    uid, reason = target_from_message(message, command.args or "")
    if not uid:
        return await message.answer("Ответь на сообщение пользователя командой /ban [причина] или укажи ID.")
    await bot.ban_chat_member(message.chat.id, uid)
    await message.answer(f"🔨 Пользователь {uid} заблокирован.\nПричина: {reason or 'не указана'}")

@dp.message(Command("kick"))
async def kick_user(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot) or not await require_bot_admin(message, bot):
        return
    uid, reason = target_from_message(message, command.args or "")
    if not uid:
        return await message.answer("Ответь на сообщение командой /kick или укажи ID.")
    await bot.ban_chat_member(message.chat.id, uid)
    await bot.unban_chat_member(message.chat.id, uid)
    await message.answer(f"👢 Пользователь {uid} исключён.\nПричина: {reason or 'не указана'}")

@dp.message(Command("mute"))
async def mute_user(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot) or not await require_bot_admin(message, bot):
        return
    uid, reason = target_from_message(message, command.args or "")
    if not uid:
        return await message.answer("Ответь на сообщение командой /mute или укажи ID.")
    await bot.restrict_chat_member(message.chat.id, uid, ChatPermissions(can_send_messages=False))
    await message.answer(f"🔇 Пользователь {uid} получил мут.\nПричина: {reason or 'не указана'}")

@dp.message(Command("unmute"))
async def unmute_user(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot) or not await require_bot_admin(message, bot):
        return
    uid, _ = target_from_message(message, command.args or "")
    if not uid:
        return await message.answer("Ответь на сообщение командой /unmute или укажи ID.")
    await bot.restrict_chat_member(
        message.chat.id, uid,
        ChatPermissions(can_send_messages=True, can_send_photos=True, can_send_videos=True,
                        can_send_audios=True, can_send_documents=True, can_send_polls=True,
                        can_send_other_messages=True, can_add_web_page_previews=True)
    )
    await message.answer(f"🔊 Мут с пользователя {uid} снят.")

@dp.message(Command("warn"))
async def warn_user(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot):
        return
    uid, reason = target_from_message(message, command.args or "")
    if not uid:
        return await message.answer("Ответь на сообщение командой /warn [причина] или укажи ID.")
    db.execute("INSERT INTO warnings(chat_id,user_id,reason,by_user,created_at) VALUES(?,?,?,?,?)",
               (message.chat.id, uid, reason or "не указана", message.from_user.id, datetime.utcnow().isoformat()))
    db.commit()
    count = db.execute("SELECT COUNT(*) n FROM warnings WHERE chat_id=? AND user_id=?", (message.chat.id, uid)).fetchone()["n"]
    await message.answer(f"⚠️ Предупреждение выдано пользователю {uid}. Всего: {count}/3.")
    if count >= 3 and await require_bot_admin(message, bot):
        await bot.restrict_chat_member(message.chat.id, uid, ChatPermissions(can_send_messages=False))
        await message.answer("Пользователь получил мут за 3 предупреждения.")

@dp.message(Command("warnings"))
async def show_warnings(message: Message, command: CommandObject):
    uid, _ = target_from_message(message, command.args or "")
    if not uid and message.reply_to_message:
        uid = message.reply_to_message.from_user.id
    if not uid:
        return await message.answer("Ответь на сообщение или укажи ID: /warnings ID")
    rows = db.execute("SELECT reason,created_at FROM warnings WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT 10",
                      (message.chat.id, uid)).fetchall()
    await message.answer("⚠️ Предупреждения:\n" + ("\n".join(f"• {r['reason']} ({r['created_at'][:10]})" for r in rows) if rows else "Нет предупреждений."))

@dp.message(Command("rules"))
async def show_rules(message: Message):
    if message.chat.type == "private":
        return await message.answer("Правила групп настраиваются отдельно в каждой группе.")
    await message.answer("📖 ПРАВИЛА\n" + get_setting(message.chat.id)["rules"])

@dp.message(Command("setrules"))
async def set_rules(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot):
        return
    value = (command.args or "").strip()
    if not value:
        return await message.answer("Формат: /setrules текст правил")
    get_setting(message.chat.id)
    db.execute("UPDATE group_settings SET rules=? WHERE chat_id=?", (value, message.chat.id))
    db.commit()
    await message.answer("Правила группы обновлены.")

@dp.message(Command("setwelcome"))
async def set_welcome(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot):
        return
    value = (command.args or "").strip()
    if not value:
        return await message.answer("Формат: /setwelcome Добро пожаловать, {имя}!")
    get_setting(message.chat.id)
    db.execute("UPDATE group_settings SET welcome=? WHERE chat_id=?", (value, message.chat.id))
    db.commit()
    await message.answer("Приветствие сохранено.")

@dp.message(Command("setgoodbye"))
async def set_goodbye(message: Message, command: CommandObject, bot: Bot):
    if not await require_group_admin(message, bot):
        return
    value = (command.args or "").strip()
    if not value:
        return await message.answer("Формат: /setgoodbye До встречи, {имя}!")
    get_setting(message.chat.id)
    db.execute("UPDATE group_settings SET goodbye=? WHERE chat_id=?", (value, message.chat.id))
    db.commit()
    await message.answer("Прощание сохранено.")

@dp.message(Command("antilink_on"))
async def antilink_on(message: Message, bot: Bot):
    if not await require_group_admin(message, bot):
        return
    get_setting(message.chat.id)
    db.execute("UPDATE group_settings SET antilink=1 WHERE chat_id=?", (message.chat.id,))
    db.commit()
    await message.answer("🔗 Фильтр ссылок включён.")

@dp.message(Command("antilink_off"))
async def antilink_off(message: Message, bot: Bot):
    if not await require_group_admin(message, bot):
        return
    get_setting(message.chat.id)
    db.execute("UPDATE group_settings SET antilink=0 WHERE chat_id=?", (message.chat.id,))
    db.commit()
    await message.answer("Фильтр ссылок выключен.")

@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def button_workflows(message: Message, bot: Bot):
    if not message.from_user or not message.text:
        raise SkipHandler
    key = (message.chat.id, message.from_user.id)
    if key in chat_steps:
        if not await require_group_admin(message, bot):
            chat_steps.pop(key, None); return
        field = chat_steps.pop(key)
        db.execute(f"UPDATE group_settings SET {field}=? WHERE chat_id=?", (message.text[:3000], message.chat.id)); db.commit()
        return await message.answer("✅ Настройка сохранена.", reply_markup=CHAT_MENU)
    state = mod_steps.get(key)
    if not state:
        raise SkipHandler
    if not await require_group_admin(message, bot):
        mod_steps.pop(key, None); return
    if state["step"] == "target":
        target = message.reply_to_message.from_user.id if message.reply_to_message and message.reply_to_message.from_user else (int(message.text.strip()) if message.text.strip().isdigit() else None)
        if target is None and message.text.strip().startswith("@"):
            found = db.execute("SELECT user_id FROM users WHERE lower(username)=?", (message.text.strip()[1:].lower(),)).fetchone()
            target = int(found["user_id"]) if found else None
        if not target:
            return await message.answer("Не смог определить участника. Ответь на его сообщение или отправь числовой ID.")
        state["target"] = target
        if state["action"] == "warnings":
            mod_steps.pop(key, None)
            rows = db.execute("SELECT reason,created_at FROM warnings WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT 10", (message.chat.id,target)).fetchall()
            return await message.answer("📋 Предупреждения:\n" + ("\n".join(f"• {r['reason']} ({r['created_at'][:10]})" for r in rows) if rows else "Нет предупреждений."))
        if state["action"] == "unmute":
            if not await require_bot_admin(message, bot): mod_steps.pop(key,None); return
            await bot.restrict_chat_member(message.chat.id,target,ChatPermissions(can_send_messages=True,can_send_photos=True,can_send_videos=True,can_send_audios=True,can_send_documents=True,can_send_polls=True,can_send_other_messages=True,can_add_web_page_previews=True))
            mod_steps.pop(key,None); return await message.answer(f"🔊 Мут снят с {target}.")
        state["step"] = "reason"
        return await message.answer("Напиши причину одним сообщением. Если причины нет — отправь точку .")
    if state["step"] == "reason":
        action, target = state["action"], state["target"]
        reason = "не указана" if message.text.strip() == "." else message.text.strip()[:500]
        if action in {"ban","kick","mute"} and not await require_bot_admin(message,bot):
            mod_steps.pop(key,None); return
        if action == "ban": await bot.ban_chat_member(message.chat.id,target)
        elif action == "kick":
            await bot.ban_chat_member(message.chat.id,target); await bot.unban_chat_member(message.chat.id,target)
        elif action == "mute": await bot.restrict_chat_member(message.chat.id,target,ChatPermissions(can_send_messages=False))
        elif action == "warn":
            db.execute("INSERT INTO warnings(chat_id,user_id,reason,by_user,created_at) VALUES(?,?,?,?,?)",(message.chat.id,target,reason,message.from_user.id,datetime.utcnow().isoformat())); db.commit()
        mod_steps.pop(key,None)
        labels = {"ban":"заблокирован", "kick":"исключён", "mute":"получил мут", "warn":"получил предупреждение"}
        return await message.answer(f"✅ Пользователь {target} {labels[action]}.\nПричина: {reason}")
    raise SkipHandler

@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.in_({"бан", "Бан", "кик", "Кик", "мут", "Мут", "размут", "Размут", "варн", "Варн", "пред", "Пред", "предупреждения", "Предупреждения"}))
async def simple_group_words(message: Message, bot: Bot):
    if not message.from_user or not await require_group_admin(message, bot): return
    mapping={"бан":"ban","Бан":"ban","кик":"kick","Кик":"kick","мут":"mute","Мут":"mute","размут":"unmute","Размут":"unmute","варн":"warn","Варн":"warn","пред":"warn","Пред":"warn","предупреждения":"warnings","Предупреждения":"warnings"}
    action=mapping[message.text]
    mod_steps[(message.chat.id,message.from_user.id)]={"action":action,"step":"target"}
    await message.answer(f"◆ OXYGEN · {message.text.upper()}\n\nОтветь на сообщение участника или отправь его Telegram ID.")

@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.in_({"правила", "Правила"}))
async def simple_rules_word(message: Message):
    await message.answer("◆ ПРАВИЛА ГРУППЫ\n\n"+get_setting(message.chat.id)["rules"])

@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.in_({"ссылки вкл", "Ссылки вкл", "антиссылки вкл", "Антиссылки вкл", "ссылки выкл", "Ссылки выкл", "антиссылки выкл", "Антиссылки выкл"}))
async def simple_links_words(message: Message, bot: Bot):
    if not await require_group_admin(message,bot): return
    value=1 if message.text.lower().endswith("вкл") else 0
    db.execute("UPDATE group_settings SET antilink=? WHERE chat_id=?",(value,message.chat.id)); db.commit()
    await message.answer("◆ OXYGEN · ФИЛЬТР ССЫЛОК\n\n"+("Включён." if value else "Выключен."))

@dp.message(F.new_chat_members)
async def welcome_new(message: Message):
    settings = get_setting(message.chat.id)
    for user in message.new_chat_members:
        if user.is_bot:
            continue
        text = settings["welcome"].replace("{имя}", user.full_name).replace("{username}", "@" + (user.username or "нет"))
        await message.answer(text)

@dp.message(F.left_chat_member)
async def goodbye(message: Message):
    user = message.left_chat_member
    if user:
        settings = get_setting(message.chat.id)
        text = settings["goodbye"].replace("{имя}", user.full_name).replace("{username}", "@" + (user.username or "нет"))
        await message.answer(text)

@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def group_filters(message: Message, bot: Bot):
    if not message.from_user or message.from_user.is_bot:
        return
    save_user(message.from_user)
    settings = get_setting(message.chat.id)
    if settings["antilink"] and message.text and re.search(r"(https?://|t\.me/|www\.)", message.text, re.I):
        member = await bot.get_chat_member(message.chat.id, message.from_user.id)
        if member.status not in ("administrator", "creator"):
            try:
                await message.delete()
            except Exception:
                pass

# ===================== ANONYMOUS CHAT =====================
def anon_pair(uid: int):
    return db.execute("SELECT peer_id FROM anon_pairs WHERE user_id=?", (uid,)).fetchone()

def anon_waiting(uid: int):
    return db.execute("SELECT 1 FROM anon_queue WHERE user_id=?", (uid,)).fetchone() is not None

async def connect_anonymous(message: Message, target_id: int):
    uid = message.from_user.id
    if uid == target_id:
        return await message.answer("Это твоя собственная ссылка 🙂", reply_markup=ANON_IDLE_MENU)
    if anon_pair(uid):
        return await message.answer("Сначала заверши текущий диалог.", reply_markup=ANON_ACTIVE_MENU)
    if anon_pair(target_id):
        return await message.answer("Этот собеседник сейчас занят. Попробуй позже.", reply_markup=ANON_IDLE_MENU)
    if anon_waiting(uid):
        db.execute("DELETE FROM anon_queue WHERE user_id=?", (uid,))
    if anon_waiting(target_id):
        db.execute("DELETE FROM anon_queue WHERE user_id=?", (target_id,))
    db.execute("INSERT OR REPLACE INTO anon_pairs(user_id,peer_id) VALUES(?,?)", (uid,target_id))
    db.execute("INSERT OR REPLACE INTO anon_pairs(user_id,peer_id) VALUES(?,?)", (target_id,uid))
    db.commit()
    await message.answer("🕶 Анонимный диалог начат. Можешь писать сюда — твои имя и username собеседнику не показываются.", reply_markup=ANON_ACTIVE_MENU)
    try:
        await message.bot.send_message(target_id, "🕶 К тебе подключился собеседник по твоей ссылке. Общение анонимное.", reply_markup=ANON_ACTIVE_MENU)
    except Exception:
        db.execute("DELETE FROM anon_pairs WHERE user_id IN (?,?)", (uid,target_id)); db.commit()
        await message.answer("Не удалось связаться с пользователем. Возможно, он заблокировал бота.", reply_markup=ANON_IDLE_MENU)

@dp.message(F.text == "🕶 Анонимный чат")
async def anon_menu(message: Message):
    if message.chat.type != "private":
        return await message.answer("Открой личный чат с ботом.")
    if anon_pair(message.from_user.id):
        return await message.answer("У тебя уже есть активный диалог.", reply_markup=ANON_ACTIVE_MENU)
    if anon_waiting(message.from_user.id):
        return await message.answer("Ищем собеседника…", reply_markup=ANON_WAIT_MENU)
    await message.answer("🕶 АНОНИМНЫЙ ЧАТ\n\nНайди случайного собеседника или поделись личной ссылкой, чтобы люди могли написать именно тебе.", reply_markup=ANON_IDLE_MENU)

@dp.message(Command("anon_start"))
@dp.message(F.text == "🔎 Найти случайного собеседника")
@dp.message(F.text == "🟢 Найти собеседника")
async def anon_start(message: Message):
    if message.chat.type != "private":
        return await message.answer("Анонимный чат запускается только в личке с ботом.")
    uid = message.from_user.id
    if anon_pair(uid):
        return await message.answer("Ты уже в диалоге.", reply_markup=ANON_ACTIVE_MENU)
    db.execute("INSERT OR IGNORE INTO anon_queue(user_id) VALUES(?)", (uid,))
    waiting = db.execute("SELECT user_id FROM anon_queue WHERE user_id<>? ORDER BY rowid LIMIT 1", (uid,)).fetchone()
    if waiting:
        peer = int(waiting["user_id"])
        db.execute("DELETE FROM anon_queue WHERE user_id IN (?,?)", (uid, peer))
        db.execute("INSERT OR REPLACE INTO anon_pairs(user_id,peer_id) VALUES(?,?)", (uid,peer))
        db.execute("INSERT OR REPLACE INTO anon_pairs(user_id,peer_id) VALUES(?,?)", (peer,uid))
        db.commit()
        await message.answer("🕶 Собеседник найден! Пишите прямо сюда. Имена и username не раскрываются.", reply_markup=ANON_ACTIVE_MENU)
        try:
            await message.bot.send_message(peer, "🕶 Собеседник найден! Пишите прямо сюда. Имена и username не раскрываются.", reply_markup=ANON_ACTIVE_MENU)
        except Exception:
            db.execute("DELETE FROM anon_pairs WHERE user_id IN (?,?)", (uid,peer)); db.commit()
            await message.answer("Не удалось доставить уведомление. Начни поиск ещё раз.", reply_markup=ANON_IDLE_MENU)
    else:
        db.commit()
        await message.answer("🔎 Ищем собеседника. Кнопка отмены доступна только пока идёт поиск.", reply_markup=ANON_WAIT_MENU)

@dp.message(F.text == "🔗 Моя ссылка для общения")
async def my_anon_link(message: Message, bot: Bot):
    uid = message.from_user.id
    row = db.execute("SELECT token FROM anon_links WHERE owner_id=?", (uid,)).fetchone()
    if not row:
        token = secrets.token_urlsafe(12).replace('-', '').replace('_', '')[:20]
        db.execute("INSERT INTO anon_links(token,owner_id,created_at) VALUES(?,?,?)", (token,uid,datetime.utcnow().isoformat()))
        db.commit()
    else:
        token = row["token"]
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=chat_{token}"
    current_markup = ANON_ACTIVE_MENU if anon_pair(uid) else (ANON_WAIT_MENU if anon_waiting(uid) else ANON_IDLE_MENU)
    await message.answer("🔗 ТВОЯ АНОНИМНАЯ ССЫЛКА\n\n" + link + "\n\nОтправляй её людям. Когда человек откроет ссылку и нажмёт Start, вы сможете общаться через бота без раскрытия username.", reply_markup=current_markup)

@dp.callback_query(F.data.startswith("seller_contact:"))
async def seller_contact(callback: CallbackQuery, bot: Bot):
    try: seller_id = int(callback.data.split(":",1)[1])
    except Exception: return await callback.answer("Некорректный продавец.", show_alert=True)
    if not db.execute("SELECT 1 FROM gold_sellers WHERE user_id=?", (seller_id,)).fetchone():
        return await callback.answer("Продавец больше не зарегистрирован.", show_alert=True)
    if callback.from_user.id == seller_id:
        return await callback.answer("Это твой профиль.", show_alert=True)
    if anon_pair(callback.from_user.id):
        return await callback.answer("Сначала заверши текущий диалог.", show_alert=True)
    if anon_pair(seller_id):
        return await callback.answer("Продавец сейчас занят. Попробуй позже.", show_alert=True)
    try:
        await bot.send_message(seller_id, "📩 Покупатель хочет связаться с тобой анонимно. Ответь кнопкой ниже, чтобы начать диалог.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💬 Начать анонимный диалог", callback_data=f"seller_accept:{callback.from_user.id}")]]))
    except Exception:
        return await callback.answer("Продавец ещё не запускал OXYGEN или недоступен.", show_alert=True)
    await callback.answer("Запрос отправлен продавцу. Твоё имя ему не раскрывается.", show_alert=True)

@dp.callback_query(F.data.startswith("seller_accept:"))
async def seller_accept_anon(callback: CallbackQuery, bot: Bot):
    try: buyer_id = int(callback.data.split(":",1)[1])
    except Exception: return await callback.answer("Некорректный запрос.", show_alert=True)
    if not db.execute("SELECT 1 FROM gold_sellers WHERE user_id=?", (callback.from_user.id,)).fetchone():
        return await callback.answer("Эта функция доступна только продавцам.", show_alert=True)
    if anon_pair(callback.from_user.id) or anon_pair(buyer_id):
        return await callback.answer("Один из участников уже занят.", show_alert=True)
    db.execute("INSERT OR REPLACE INTO anon_pairs(user_id,peer_id) VALUES(?,?)", (buyer_id,callback.from_user.id))
    db.execute("INSERT OR REPLACE INTO anon_pairs(user_id,peer_id) VALUES(?,?)", (callback.from_user.id,buyer_id)); db.commit()
    await callback.answer("Диалог начат.")
    await callback.message.answer("Ты подключился к анонимному диалогу. Имя и username покупателя скрыты.", reply_markup=ANON_ACTIVE_MENU)
    try: await bot.send_message(buyer_id,"🕶 Продавец принял запрос. Можете общаться анонимно.",reply_markup=ANON_ACTIVE_MENU)
    except Exception:
        db.execute("DELETE FROM anon_pairs WHERE user_id IN (?,?)",(buyer_id,callback.from_user.id));db.commit()

@dp.message(Command("anon_stop"))
@dp.message(F.text == "✖️ Отменить поиск")
@dp.message(F.text == "⛔ Завершить диалог")
@dp.message(F.text == "⛔ Завершить чат")
async def anon_stop(message: Message):
    uid = message.from_user.id
    row = anon_pair(uid)
    was_waiting = anon_waiting(uid)
    db.execute("DELETE FROM anon_queue WHERE user_id=?", (uid,))
    db.execute("DELETE FROM anon_pairs WHERE user_id=?", (uid,))
    if row:
        db.execute("DELETE FROM anon_pairs WHERE user_id=?", (row["peer_id"],))
        try: await message.bot.send_message(row["peer_id"], "Собеседник завершил диалог. Можешь вернуться в меню анонимного чата.", reply_markup=ANON_IDLE_MENU)
        except Exception: pass
    db.commit()
    if was_waiting and not row:
        await message.answer("Поиск отменён.", reply_markup=ANON_IDLE_MENU)
    elif row:
        await message.answer("Диалог завершён.", reply_markup=ANON_IDLE_MENU)
    else:
        await message.answer("Сейчас нет активного диалога или поиска.", reply_markup=ANON_IDLE_MENU)

@dp.message(Command("anon_next"))
@dp.message(F.text == "⏭ Следующий собеседник")
@dp.message(F.text == "⏭ Следующий")
async def anon_next(message: Message):
    uid = message.from_user.id
    row = anon_pair(uid)
    if not row:
        return await message.answer("Сейчас нет активного диалога. Сначала найди собеседника.", reply_markup=ANON_IDLE_MENU)
    peer = row["peer_id"]
    db.execute("DELETE FROM anon_pairs WHERE user_id IN (?,?)", (uid,peer)); db.commit()
    try: await message.bot.send_message(peer,"Собеседник перешёл к поиску нового диалога.",reply_markup=ANON_IDLE_MENU)
    except Exception: pass
    await anon_start(message)

@dp.message(F.text == "↩️ В главное меню")
async def anon_back(message: Message):
    await message.answer("Главное меню OXYGEN.", reply_markup=main_menu_for(message.from_user.id))

@dp.message(Command("anon_link"))
async def anon_link_command(message: Message, bot: Bot):
    await my_anon_link(message, bot)

# ===================== SUPPORT TICKETS =====================
@dp.message(F.text == "🆘 Поддержка")
async def support_button(message: Message):
    await message.answer("Напиши вопрос одним сообщением командой /support твой вопрос.")

@dp.message(Command("support"))
async def support(message: Message, command: CommandObject):
    text = (command.args or "").strip()
    if not text:
        return await message.answer("Напиши: /support твой вопрос")
    cur = db.execute("INSERT INTO tickets(user_id,text,created_at) VALUES(?,?,?)",
                     (message.from_user.id, text, datetime.utcnow().isoformat()))
    db.commit()
    ticket_id = cur.lastrowid
    admins = [OWNER_ID] + [r["user_id"] for r in db.execute("SELECT user_id FROM admins").fetchall()]
    for aid in set(admins):
        try:
            await message.bot.send_message(aid, f"📩 Обращение #{ticket_id}\nОт: {message.from_user.full_name} (ID {message.from_user.id})\n\n{text}\n\nОтвет: /reply {message.from_user.id} текст")
        except Exception:
            pass
    await message.answer(f"Обращение #{ticket_id} отправлено администрации.")

@dp.message(Command("reply"))
async def reply_ticket(message: Message, command: CommandObject):
    if not is_admin(message.from_user.id):
        return await message.answer("Нет доступа.")
    parts = (command.args or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[0].isdigit():
        return await message.answer("Формат: /reply ID текст")
    try:
        await message.bot.send_message(int(parts[0]), "📩 Ответ администрации OXYGEN:\n\n" + parts[1])
        await message.answer("Ответ отправлен.")
    except Exception as e:
        await message.answer(f"Не удалось отправить ответ: {e}")

@dp.message(Command("payment"))
@dp.message(F.text == "💳 Способы оплаты")
async def public_payment_methods(message: Message):
    await message.answer("Способы оплаты показываются только после выбора конкретного продавца в разделе 💎 Gold → 🛒 Купить Gold.",reply_markup=GOLD_MENU)


# ===================== CHANNELS & REVIEWS =====================
@dp.message(Command("setchannel"))
async def set_channel(message: Message, command: CommandObject):
    if not is_admin(message.from_user.id):
        return await message.answer("Нет доступа.")
    channel = (command.args or "").strip()
    if not channel.startswith("@"):
        return await message.answer("Формат: /setchannel @username_канала")
    db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('channel',?)", (channel,))
    db.commit()
    await message.answer(f"Канал публикаций установлен: {channel}. Добавь туда OXYGEN администратором с правом публикации.")

@dp.message(Command("publish"))
async def publish(message: Message, command: CommandObject):
    if not is_admin(message.from_user.id):
        return await message.answer("Нет доступа.")
    channel = db.execute("SELECT value FROM settings WHERE key='channel'").fetchone()
    text = (command.args or "").strip()
    if not channel or not text:
        return await message.answer("Сначала /setchannel @канал, затем /publish текст публикации")
    try:
        await message.bot.send_message(channel["value"], text)
        await message.answer("Публикация отправлена.")
    except Exception as e:
        await message.answer(f"Ошибка публикации. Проверь права бота в канале: {e}")

@dp.message(Command("review"))
async def review(message: Message, command: CommandObject):
    parts = (command.args or "").split(maxsplit=2)
    if len(parts) != 3 or not parts[0].isdigit() or not parts[1].isdigit() or not 1 <= int(parts[1]) <= 5:
        return await message.answer("Формат: /review ID_продавца оценка_1-5 текст_отзыва")
    seller, rating, body = int(parts[0]), int(parts[1]), parts[2]
    if seller == message.from_user.id:
        return await message.answer("Нельзя оставить отзыв самому себе.")
    if not db.execute("SELECT 1 FROM gold_sellers WHERE user_id=?", (seller,)).fetchone():
        return await message.answer("Отзывы можно оставлять только зарегистрированным продавцам Gold.")
    db.execute("INSERT INTO reviews(seller_id,buyer_id,rating,review,created_at) VALUES(?,?,?,?,?)",
               (seller, message.from_user.id, rating, body, datetime.utcnow().isoformat()))
    db.commit()
    rows = db.execute("SELECT COUNT(*) n, AVG(rating) avg FROM reviews WHERE seller_id=?", (seller,)).fetchone()
    await message.answer(f"Отзыв сохранён. У продавца {rows['n']} отзыв(ов), средняя оценка {rows['avg']:.1f}/5. Отзывы не подтверждают сделку автоматически.")

# ===================== ANON MESSAGE RELAY =====================
@dp.message(F.chat.type == "private")
async def private_relay(message: Message, bot: Bot):
    if not message.from_user or message.from_user.is_bot:
        return
    save_user(message.from_user)
    if message.text and message.text.startswith("/"):
        return
    pair = db.execute("SELECT peer_id FROM anon_pairs WHERE user_id=?", (message.from_user.id,)).fetchone()
    if not pair:
        await message.answer("Сейчас нет активного анонимного диалога. Открой раздел «Анонимный чат», чтобы найти собеседника или получить личную ссылку.", reply_markup=main_menu_for(message.from_user.id))
        return
    try:
        await bot.copy_message(pair["peer_id"], message.chat.id, message.message_id)
    except Exception:
        db.execute("DELETE FROM anon_pairs WHERE user_id IN (?,?)", (message.from_user.id, pair["peer_id"]))
        db.commit()
        await message.answer("Не удалось доставить сообщение. Пара завершена — начни новый поиск.")

async def main():
    init_db()
    # Hosting: set BOT_TOKEN in the platform's Environment Variables / Secrets.
    # Local run: if BOT_TOKEN is absent, the script asks for it in the console.
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token and sys.stdin.isatty():
        token = input("ОБЯЗАТЕЛЬНО: введи НОВЫЙ токен BotFather (ввод не сохраняется в исходнике): ").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN обязателен. На хостинге добавь переменную BOT_TOKEN в Secrets / Environment Variables.")
    bot = Bot(token=token)
    try:
        me = await bot.get_me()
        print(f"OXYGEN V10.2 запущен: @{me.username}")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        db.close()

if __name__ == "__main__":
    asyncio.run(main())
