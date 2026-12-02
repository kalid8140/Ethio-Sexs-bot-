import os
import asyncio
import sqlite3
import logging
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

# ================ CONFIGURATION ================

BOT_TOKEN = os.getenv("BOT_TOKEN")

ADMIN_IDS = {
    7555418802,
    7158230549,
    7976705039
}

PAYMENT_NUMBER = "0932308875"
PAYMENT_NAME = "ወጋዬ / Wagaye"

# Default database is local. Set DB_PATH to /var/data/payments.db
# after attaching a Persistent Disk on Render.
DB_PATH = os.getenv("DB_PATH", "payments.db")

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

# ================ LOGGING ================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ================ DATABASE ================

db_directory = os.path.dirname(DB_PATH)

if db_directory:
    os.makedirs(db_directory, exist_ok=True)


def get_db():
    return sqlite3.connect(DB_PATH, timeout=30)


def init_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                package TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TEXT,
                approved_by INTEGER
            )
        """)
        db.commit()


def create_payment(user_id, username, full_name, package):
    with get_db() as db:
        cursor = db.execute("""
            INSERT INTO payments
            (user_id, username, full_name, package, status, created_at)
            VALUES (?, ?, ?, ?, 'pending', ?)
        """, (
            user_id,
            username or "",
            full_name or "",
            package,
            datetime.utcnow().isoformat()
        ))

        db.commit()
        return cursor.lastrowid


def get_payment(payment_id):
    with get_db() as db:
        return db.execute("""
            SELECT id, user_id, username, full_name,
                   package, status, created_at, approved_by
            FROM payments WHERE id = ?
        """, (payment_id,)).fetchone()


def process_payment(payment_id, status, admin_id):
    """
    Atomic update: only one admin can process
    a pending payment.
    """
    with get_db() as db:
        cursor = db.execute("""
            UPDATE payments
            SET status = ?, approved_by = ?
            WHERE id = ? AND status = 'pending'
        """, (status, admin_id, payment_id))

        db.commit()
        return cursor.rowcount == 1


init_database()

# ================ BOT INITIALIZATION ================

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is missing!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class PaymentState(StatesGroup):
    waiting_receipt = State()


# ================ MAIN KEYBOARD ================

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
                text="Under 18",
                callback_data="age_no"
            )
        ]
    ]
)

package_keyboard = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="⭐ VIP - 4,000 Birr",
                callback_data="pkg_vip"
            )
        ],
        [
            InlineKeyboardButton(
                text="⭐ VVIP - 6,000 Birr",
                callback_data="pkg_vvip"
            )
        ],
        [
            InlineKeyboardButton(
                text="⭐ Special - 8,000 Birr",
                callback_data="pkg_special"
            )
        ],
        [
            InlineKeyboardButton(
                text="⭐ All Channels - 10,000 Birr",
                callback_data="pkg_all"
            )
        ]
    ]
)


# ================ START COMMAND ================

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "Welcome to our service! ❤️\n\n"
        "This service is strictly for adults aged 18 or older.\n"
        "Please confirm that you are at least 18 years old.",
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


# ================ PAYMENT INFORMATION ================

PAYMENT_TEXT = (
    "✅ ቴሌ ብር / Telebirr\n\n"
    f"👉 {PAYMENT_NUMBER}\n"
    f"👉 ስም - {PAYMENT_NAME}\n\n"
    "✅ ክፍያ ከፈጸሙ በኋላ ደረሰኝ "
    "(Screenshot) በመላክ አገልግሎት ማግኘት ይችላሉ።\n\n"
    "✅ ክፍያ ቅድሚያ ነው።\n"
    "አገልግሎት የሚሰጠው ክፍያ ለፈጸሙ ብቻ ነው።\n\n"
    "❌ ምንም ነገር በነፃ የለም።"
)


@dp.message(F.text == "💸 ለመክፈል 💵")
async def payment_info(message: Message):
    await message.answer(
        PAYMENT_TEXT +
        "\n\n💋 VIP package ለመምረጥ "
        "የVIP ቁልፉን ይጫኑ።"
    )


# ================ VIP MENU ================

@dp.message(F.text == "💋 VIP ለመቀላቀል 🔞")
async def vip_menu(message: Message):
    await message.answer(
        "💋 VIP MEMBERSHIP\n\n"
        "ከታች ያሉትን package ይምረጡ።\n\n"
        "⭐ 1. Habeshan VIP — 4,000 Birr\n\n"
        "⭐ 2. Habeshan VVIP — 6,000 Birr\n\n"
        "⭐ 3. Habeshan Special — 8,000 Birr\n\n"
        "⭐ 4. All Channels — 10,000 Birr\n\n"
        "ክፍያ ከተረጋገጠ በኋላ "
        "የመግቢያ ሊንክ ይላክልዎታል።",
        reply_markup=package_keyboard
    )


# ================ PACKAGE SELECTION ================

@dp.callback_query(F.data.startswith("pkg_"))
async def select_package(callback: CallbackQuery, state: FSMContext):

    package_id = callback.data.replace("pkg_", "", 1)
    package = PACKAGES.get(package_id)

    if not package:
        await callback.answer("Invalid package.", show_alert=True)
        return

    await state.update_data(package=package_id)
    await state.set_state(PaymentState.waiting_receipt)

    await callback.message.answer(
        f"✅ Package: {package['name']}\n"
        f"💰 Price: {package['price']}\n\n"
        f"✅ Telebirr: {PAYMENT_NUMBER}\n"
        f"✅ Name: {PAYMENT_NAME}\n\n"
        "ክፍያዎን ከፈጸሙ በኋላ "
        "ደረሰኝ Screenshot እዚህ ይላኩ።\n\n"
        "Admin ከማረጋገጡ በኋላ "
        "የVIP መግቢያ ሊንክ ይላክልዎታል።"
    )

    await callback.answer()


# ================ RECEIVE PAYMENT RECEIPT ================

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
        user_id=message.from_user.id,
        username=message.from_user.username,
        full_name=message.from_user.full_name,
        package=package_id
    )

    caption = (
        "💰 NEW PAYMENT RECEIPT\n\n"
        f"🆔 Payment ID: {payment_id}\n"
        f"👤 Name: {message.from_user.full_name}\n"
        f"🆔 User ID: {message.from_user.id}\n"
        f"📦 Package: {package['name']}\n"
        f"💵 Price: {package['price']}\n\n"
        "Please verify the actual payment in Telebirr."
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

    successful_notifications = 0

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_photo(
                chat_id=admin_id,
                photo=message.photo[-1].file_id,
                caption=caption,
                reply_markup=admin_keyboard
            )
            successful_notifications += 1

        except Exception:
            logger.exception(
                "Could not notify admin %s", admin_id
            )

    if successful_notifications == 0:
        # Do not leave a payment waiting without informing the user.
        await message.answer(
            "⚠️ Admin notification failed. "
            "Please contact support and try again later."
        )
        return

    await message.answer(
        "✅ ደረሰኝዎ ተቀብለናል።\n\n"
        "Admin ክፍያዎን እያረጋገጠ ነው።\n"
        "እባክዎ ይጠብቁ።"
    )

    await state.clear()


@dp.message(PaymentState.waiting_receipt)
async def receipt_not_photo(message: Message):
    await message.answer(
        "እባክዎ Screenshot ደረሰኝን "
        "akka PHOTO ergaa."
    )


# ================ ADMIN APPROVAL ================

@dp.callback_query(F.data.startswith("approve_"))
async def approve_payment(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer(
            "You are not authorized.",
            show_alert=True
        )
        return

    payment_id = int(callback.data.split("_", 1)[1])
    payment = get_payment(payment_id)

    if not payment:
        await callback.answer("Payment not found.", show_alert=True)
        return

    if payment[5] != "pending":
        await callback.answer(
            "This payment was already processed.",
            show_alert=True
        )
        return

    package = PACKAGES.get(payment[4])

    if not package or not package["link"]:
        await callback.answer(
            "VIP link is not configured in Render.",
            show_alert=True
        )
        return

    # Verify that only one admin can approve.
    if not process_payment(
        payment_id, "approved", callback.from_user.id
    ):
        await callback.answer(
            "Another admin already processed this payment.",
            show_alert=True
        )
        return

    try:
        await bot.send_message(
            chat_id=payment[1],
            text=(
                "✅ YOUR PAYMENT HAS BEEN APPROVED!\n\n"
                f"📦 Package: {package['name']}\n"
                f"💰 Price: {package['price']}\n\n"
                "🔗 Your VIP access link:\n"
                f"{package['link']}\n\n"
                "Thank you! ❤️"
            )
        )

        await callback.message.edit_caption(
            caption=(
                "✅ PAYMENT APPROVED\n\n"
                f"Payment ID: {payment_id}\n"
                f"Package: {package['name']}\n"
                f"Approved by: {callback.from_user.full_name}"
            ),
            reply_markup=None
        )

        await callback.answer("Payment approved!")

    except Exception:
        logger.exception("Could not send approval to user")
        await callback.answer(
            "Payment approved, but user notification failed.",
            show_alert=True
        )


# ================ ADMIN REJECTION ================

@dp.callback_query(F.data.startswith("reject_"))
async def reject_payment(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer(
            "You are not authorized.",
            show_alert=True
        )
        return

    payment_id = int(callback.data.split("_", 1)[1])
    payment = get_payment(payment_id)

    if not payment:
        await callback.answer("Payment not found.", show_alert=True)
        return

    if payment[5] != "pending":
        await callback.answer(
            "This payment was already processed.",
            show_alert=True
        )
        return

    if not process_payment(
        payment_id, "rejected", callback.from_user.id
    ):
        await callback.answer(
            "Another admin already processed this payment.",
            show_alert=True
        )
        return

    try:
        await bot.send_message(
            chat_id=payment[1],
            text=(
                "❌ Your payment could not be verified.\n\n"
                "Please contact the administrator."
            )
        )

        await callback.message.edit_caption(
            caption=(
                "❌ PAYMENT REJECTED\n\n"
                f"Payment ID: {payment_id}\n"
                f"Rejected by: {callback.from_user.full_name}"
            ),
            reply_markup=None
        )

        await callback.answer("Payment rejected!")

    except Exception:
        logger.exception("Could not notify user about rejection")
        await callback.answer("Payment rejected.")


# ================ RUN BOT ================

async def main():

    logger.info("Starting @Ethio_sexsbot")

    await bot.delete_webhook(drop_pending_updates=True)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())