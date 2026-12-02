import os
import asyncio
import sqlite3
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery,
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage


# ================= CONFIGURATION =================

BOT_TOKEN = os.getenv("BOT_TOKEN")

ADMIN_IDS = [
    7555418802,
    7158230549,
    7976705039
]

PAYMENT_NUMBER = "0932308875"
PAYMENT_NAME = "ወጋዬ / Wagaye"

DB_PATH = os.getenv("DB_PATH", "/var/data/payments.db")

PACKAGES = {
    "vip": {
        "name": "Habeshan VIP",
        "price": "4,000 Birr",
        "link": os.getenv("VIP_LINK", "")
    },
    "vvip": {
        "name": "Habeshan VVIP",
        "price": "6,000 Birr",
        "link": os.getenv("VVIP_LINK", "")
    },
    "special": {
        "name": "Habeshan Special",
        "price": "8,000 Birr",
        "link": os.getenv("SPECIAL_LINK", "")
    },
    "all": {
        "name": "All Channels",
        "price": "10,000 Birr",
        "link": os.getenv("ALL_LINK", "")
    }
}


# ================= DATABASE =================

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

db = sqlite3.connect(DB_PATH)
db.execute("""
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT,
    package TEXT,
    status TEXT DEFAULT 'pending',
    created_at TEXT
)
""")
db.commit()


def create_payment(user_id, username, package):
    cursor = db.execute("""
        INSERT INTO payments
        (user_id, username, package, status, created_at)
        VALUES (?, ?, ?, 'pending', ?)
    """, (
        user_id,
        username or "No username",
        package,
        datetime.utcnow().isoformat()
    ))
    db.commit()
    return cursor.lastrowid


def get_payment(payment_id):
    return db.execute(
        "SELECT * FROM payments WHERE id = ?",
        (payment_id,)
    ).fetchone()


def update_payment(payment_id, status):
    cursor = db.execute("""
        UPDATE payments
        SET status = ?
        WHERE id = ? AND status = 'pending'
    """, (status, payment_id))
    db.commit()
    return cursor.rowcount == 1


# ================= BOT =================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class PaymentState(StatesGroup):
    waiting_receipt = State()


# ================= KEYBOARDS =================

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="💸 ለመክፈል 💵")],
        [KeyboardButton(text="💋 VIP ለመቀላቀል 🔞")]
    ],
    resize_keyboard=True
)


age_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="18+ I confirm",
                callback_data="age_yes"
            )
        ],
        [
            InlineKeyboardButton(
                text="I am under 18",
                callback_data="age_no"
            )
        ]
    ]
)


package_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(
            text="⭐ VIP - 4,000 Birr",
            callback_data="pkg_vip"
        )],
        [InlineKeyboardButton(
            text="⭐ VVIP - 6,000 Birr",
            callback_data="pkg_vvip"
        )],
        [InlineKeyboardButton(
            text="⭐ Special - 8,000 Birr",
            callback_data="pkg_special"
        )],
        [InlineKeyboardButton(
            text="⭐ All Channels - 10,000 Birr",
            callback_data="pkg_all"
        )]
    ]
)


# ================= START =================

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "Welcome to our service!\n\n"
        "You must be 18 or older to continue.\n"
        "Only lawful, consensual adult content is permitted.\n\n"
        "Please confirm your age:",
        reply_markup=age_keyboard
    )


@dp.callback_query(F.data == "age_yes")
async def age_yes(callback: CallbackQuery):
    await callback.message.answer(
        "Welcome! ❤️\n\n"
        "Choose the service you want:",
        reply_markup=main_keyboard
    )
    await callback.answer()


@dp.callback_query(F.data == "age_no")
async def age_no(callback: CallbackQuery):
    await callback.message.answer(
        "Sorry. This service is only for adults aged 18 or older."
    )
    await callback.answer()


# ================= PAYMENT INFORMATION =================

@dp.message(F.text == "💸 ለመክፈል 💵")
async def payment_info(message: Message):

    text = (
        "✅ ቴል ብር / Telebirr\n\n"
        "👉 0932308875\n"
        "👉 ስም - ወጋዬ / Wagaye\n\n"
        "✅ ክፍያ ከፈጸሙ በኋላ "
        "ደረሰኝ (Screenshot) እዚህ ይላኩ።\n\n"
        "✅ ክፍያ ቅድሚያ ነው። "
        "አገልግሎት የሚሰጠው ክፍያ ለፈጸሙ ብቻ ነው።\n\n"
        "❌ ምንም ነገር በነፃ የለም።"
    )

    await message.answer(text)


# ================= VIP PACKAGES =================

@dp.message(F.text == "💋 VIP ለመቀላቀል 🔞")
async def vip_menu(message: Message):

    text = (
        "💋 VIP MEMBERSHIP\n\n"
        "እባክዎ ከታች ያሉትን ፓኬጆች ይምረጡ።\n\n"
        "⭐ 1. Habeshan VIP — 4,000 Birr\n\n"
        "⭐ 2. Habeshan VVIP — 6,000 Birr\n\n"
        "⭐ 3. Habeshan Special — 8,000 Birr\n\n"
        "⭐ 4. All Channels — 10,000 Birr\n\n"
        "🟢 ክፍያው ከተረጋገጠ በኋላ "
        "የመግቢያ ሊንክ ይላክልዎታል።"
    )

    await message.answer(
        text,
        reply_markup=package_keyboard
    )


# ================= PACKAGE SELECTION =================

@dp.callback_query(F.data.startswith("pkg_"))
async def select_package(callback: CallbackQuery, state: FSMContext):

    package_id = callback.data.replace("pkg_", "")
    package = PACKAGES.get(package_id)

    if not package:
        await callback.answer("Invalid package", show_alert=True)
        return

    await state.update_data(package=package_id)

    await state.set_state(PaymentState.waiting_receipt)

    await callback.message.answer(
        f"✅ Package: {package['name']}\n"
        f"💰 Price: {package['price']}\n\n"
        f"Telebirr: {PAYMENT_NUMBER}\n"
        f"Name: {PAYMENT_NAME}\n\n"
        "Please pay first, then send your payment receipt "
        "as a screenshot here.\n\n"
        "Your access link will be sent after admin approval."
    )

    await callback.answer()


# ================= RECEIVE RECEIPT =================

@dp.message(PaymentState.waiting_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext):

    data = await state.get_data()
    package_id = data.get("package")

    if package_id not in PACKAGES:
        await message.answer("Please select your package again.")
        await state.clear()
        return

    package = PACKAGES[package_id]

    payment_id = create_payment(
        message.from_user.id,
        message.from_user.username,
        package_id
    )

    caption = (
        "💰 NEW PAYMENT RECEIPT\n\n"
        f"🆔 Payment ID: {payment_id}\n"
        f"👤 User: {message.from_user.full_name}\n"
        f"🆔 User ID: {message.from_user.id}\n"
        f"📦 Package: {package['name']}\n"
        f"💵 Price: {package['price']}\n\n"
        "Please verify the payment."
    )

    admin_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ APPROVE",
                    callback_data=f"approve_{payment_id}"
                ),
                InlineKeyboardButton(
                    text="❌ REJECT",
                    callback_data=f"reject_{payment_id}"
                )
            ]
        ]
    )

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_photo(
                chat_id=admin_id,
                photo=message.photo[-1].file_id,
                caption=caption,
                reply_markup=admin_keyboard
            )
        except Exception as error:
            print(f"Admin notification error: {error}")

    await message.answer(
        "✅ ደረሰኝዎ ተቀብለናል።\n\n"
        "Admin ክፍያዎን እስኪያረጋግጥ ይጠብቁ።"
    )

    await state.clear()


@dp.message(PaymentState.waiting_receipt)
async def receipt_not_photo(message: Message):
    await message.answer(
        "Please send your payment receipt as a photo screenshot."
    )


# ================= ADMIN APPROVE =================

@dp.callback_query(F.data.startswith("approve_"))
async def approve_payment(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Unauthorized!", show_alert=True)
        return

    payment_id = int(callback.data.split("_")[1])
    payment = get_payment(payment_id)

    if not payment:
        await callback.answer("Payment not found.", show_alert=True)
        return

    if payment[4] != "pending":
        await callback.answer("Already processed.", show_alert=True)
        return

    package = PACKAGES[payment[3]]

    if not package["link"]:
        await callback.answer(
            "Channel link is not configured.",
            show_alert=True
        )
        return

    if not update_payment(payment_id, "approved"):
        await callback.answer("Already processed.", show_alert=True)
        return

    user_id = payment[1]

    try:
        await bot.send_message(
            user_id,
            "✅ YOUR PAYMENT HAS BEEN APPROVED!\n\n"
            f"📦 Package: {package['name']}\n"
            f"💰 Paid: {package['price']}\n\n"
            f"🔗 Your VIP access link:\n{package['link']}\n\n"
            "Thank you!"
        )

        await callback.message.edit_caption(
            caption=(
                f"✅ PAYMENT APPROVED\n"
                f"Payment ID: {payment_id}\n"
                f"Package: {package['name']}\n"
                f"Approved by: {callback.from_user.full_name}"
            )
        )

        await callback.answer("Payment approved!")

    except Exception as error:
        print(f"Approval delivery error: {error}")
        await callback.answer(
            "Payment approved, but user notification failed.",
            show_alert=True
        )


# ================= ADMIN REJECT =================

@dp.callback_query(F.data.startswith("reject_"))
async def reject_payment(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Unauthorized!", show_alert=True)
        return

    payment_id = int(callback.data.split("_")[1])
    payment = get_payment(payment_id)

    if not payment:
        await callback.answer("Payment not found.", show_alert=True)
        return

    if not update_payment(payment_id, "rejected"):
        await callback.answer("Already processed.", show_alert=True)
        return

    try:
        await bot.send_message(
            payment[1],
            "❌ Your payment could not be verified.\n\n"
            "Please contact the administrator."
        )

        await callback.message.edit_caption(
            caption=(
                f"❌ PAYMENT REJECTED\n"
                f"Payment ID: {payment_id}\n"
                f"Rejected by: {callback.from_user.full_name}"
            )
        )

        await callback.answer("Payment rejected!")

    except Exception as error:
        print(f"Rejection notification error: {error}")
        await callback.answer("Payment rejected.")


# ================= RUN BOT =================

async def main():

    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN is missing!")

    print("Ethio_sexsbot is starting...")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())