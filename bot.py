import os
import sqlite3
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not TOKEN:
    raise RuntimeError("BOT_TOKEN is missing. Add it in Replit Secrets.")

bot = Bot(TOKEN)
dp = Dispatcher()
DB = "orders.db"

PRODUCTS = {
    "linux_vps": ("Linux VPS Plan", 10),
    "windows_vps": ("Windows VPS Plan", 15),
    "rdp": ("RDP Service Plan", 12),
    "cloud": ("Cloud Server Plan", 25),
}

def connect():
    return sqlite3.connect(DB)

def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_key TEXT NOT NULL,
                product_name TEXT NOT NULL,
                price INTEGER NOT NULL,
                payment_ref TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending'
            )
        """)

class OrderFlow:
    # Temporary in-memory checkout selection. For a small starter bot only.
    pending = {}

@dp.message(CommandStart())
async def start(message: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 Buy Products", callback_data="products")],
        [InlineKeyboardButton(text="📦 Available Stock", callback_data="products")],
        [InlineKeyboardButton(text="📋 My Orders", callback_data="myorders")],
        [InlineKeyboardButton(text="💳 Payment Instructions", callback_data="payment")],
    ])
    await message.answer(
        "☁️ Welcome to SM CLOUD!\nYour Cloud & VPS Service Marketplace.",
        reply_markup=kb
    )

@dp.callback_query(F.data == "products")
async def products_menu(call: CallbackQuery):
    rows = []
    for key, (name, price) in PRODUCTS.items():
        rows.append([InlineKeyboardButton(
            text=f"{name} — ${price}",
            callback_data=f"buy:{key}"
        )])
    await call.message.answer(
        "Choose a service plan. Prices are examples; confirm with admin before paying.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await call.answer()

@dp.callback_query(F.data.startswith("buy:"))
async def choose_product(call: CallbackQuery):
    key = call.data.split(":", 1)[1]
    if key not in PRODUCTS:
        await call.answer("Product not found.", show_alert=True)
        return
    OrderFlow.pending[call.from_user.id] = key
    await call.message.answer(
        "💳 Payment instructions:\n"
        "Contact the admin for the current payment details. "
        "After paying, send the transaction reference here.\n\n"
        "Do not send passwords, API keys, or other secret credentials."
    )
    await call.answer()

@dp.callback_query(F.data == "payment")
async def payment_info(call: CallbackQuery):
    await call.message.answer(
        "For bKash/Nagad payment instructions, contact the admin. "
        "Never share your PIN or OTP."
    )
    await call.answer()

@dp.message(F.text & ~F.text.startswith("/"))
async def payment_reference(message: Message):
    key = OrderFlow.pending.get(message.from_user.id)
    if not key:
        return
    name, price = PRODUCTS[key]
    ref = message.text.strip()[:200]
    with connect() as con:
        cur = con.execute(
            "INSERT INTO orders (user_id, product_key, product_name, price, payment_ref) VALUES (?, ?, ?, ?, ?)",
            (message.from_user.id, key, name, price, ref)
        )
        order_id = cur.lastrowid
    OrderFlow.pending.pop(message.from_user.id, None)
    await message.answer(
        f"✅ Order submitted!\nOrder: #{order_id}\nService: {name}\n"
        f"Price: ${price}\nStatus: Pending\n\nAdmin will review it and contact you."
    )
    if ADMIN_ID:
        await bot.send_message(
            ADMIN_ID,
            f"🔔 New order #{order_id}\nCustomer ID: {message.from_user.id}\n"
            f"Service: {name}\nPrice: ${price}\nPayment reference: {ref}\n\n"
            f"Use /approve {order_id} or /reject {order_id}."
        )

@dp.callback_query(F.data == "myorders")
async def my_orders(call: CallbackQuery):
    with connect() as con:
        rows = con.execute(
            "SELECT id, product_name, price, status FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10",
            (call.from_user.id,)
        ).fetchall()
    if not rows:
        text = "You have no orders yet."
    else:
        text = "📋 Your recent orders:\n\n" + "\n".join(
            f"#{r[0]} · {r[1]} · ${r[2]} · {r[3]}" for r in rows
        )
    await call.message.answer(text)
    await call.answer()

@dp.message(Command("orders"))
async def admin_orders(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    with connect() as con:
        rows = con.execute(
            "SELECT id, user_id, product_name, price, status FROM orders ORDER BY id DESC LIMIT 20"
        ).fetchall()
    if not rows:
        await message.answer("No orders yet.")
        return
    await message.answer("\n\n".join(
        f"#{r[0]} | User {r[1]} | {r[2]} | ${r[3]} | {r[4]}" for r in rows
    ))

@dp.message(Command("approve"))
async def approve_order(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Usage: /approve ORDER_ID")
        return
    order_id = int(parts[1])
    with connect() as con:
        row = con.execute("SELECT user_id FROM orders WHERE id=?", (order_id,)).fetchone()
        if row:
            con.execute("UPDATE orders SET status='Approved - awaiting delivery' WHERE id=?", (order_id,))
    if not row:
        await message.answer("Order not found.")
        return
    await bot.send_message(row[0], f"✅ Your order #{order_id} payment has been approved. Admin will arrange service delivery.")
    await message.answer(f"Order #{order_id} approved.")

@dp.message(Command("reject"))
async def reject_order(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("Usage: /reject ORDER_ID [reason]")
        return
    order_id = int(parts[1])
    reason = parts[2] if len(parts) > 2 else "Please contact admin."
    with connect() as con:
        row = con.execute("SELECT user_id FROM orders WHERE id=?", (order_id,)).fetchone()
        if row:
            con.execute("UPDATE orders SET status='Rejected' WHERE id=?", (order_id,))
    if not row:
        await message.answer("Order not found.")
        return
    await bot.send_message(row[0], f"❌ Your order #{order_id} was not approved. Reason: {reason}")
    await message.answer(f"Order #{order_id} rejected.")

async def main():
    if not ADMIN_ID:
        raise RuntimeError("ADMIN_ID is missing. Add your numeric Telegram user ID in Replit Secrets.")
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
