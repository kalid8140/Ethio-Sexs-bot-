import os
import asyncio
import sqlite3
import logging
from aiohttp import web
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CopyTextButton,
)

from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode


# ==================================
# CONFIGURATION
# ==================================

BOT_TOKEN = os.getenv("BOT_TOKEN")

ADMIN_IDS = {
    7555418802,
    7158230549,
    7976705039,
}

TELEBIRR_NUMBER = "0932308875"
TELEBIRR_NAME = "ወጋዬ / Wagaye"

DB_PATH = os.getenv("DB_PATH", "payments.db")


# ==================================
# VIP PACKAGES
# ==================================

PACKAGES = {
    "habeshan": {
        "name": "Habeshan VIP",
        "price": 4000,
        "link": os.getenv("HABESHAN_VIP_LINK", ""),
    },

    "vvip": {
        "name": "Habeshan VVIP",
        "price": 6000,
        "link": os.getenv("HABESHAN_VVIP_LINK", ""),
    },

    "special": {
        "name": "Habeshan Special",
        "price": 8000,
        "link": os.getenv("HABESHAN_SPECIAL_LINK", ""),
    },

    "all": {
        "name": "All Channels",
        "price": 10000,
        "link": os.getenv("ALL_CHANNELS_LINK", ""),
    },
}


if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is missing!")


# ==================================
# LOGGING
# ==================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# ==================================
# DATABASE
# ==================================

db_directory = os.path.dirname(DB_PATH)

if db_directory:
    os.makedirs(db_directory, exist_ok=True)


def db_connect():
    connection = sqlite3.connect(
        DB_PATH,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    return connection


def init_db():

    with db_connect() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                age_confirmed INTEGER DEFAULT 0
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                package_key TEXT NOT NULL,
                package_name TEXT NOT NULL,
                amount INTEGER NOT NULL,
                receipt_file_id TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TEXT NOT NULL,
                processed_by INTEGER,
                processed_at TEXT
            )
        """)

        db.commit()


def age_is_confirmed(user_id):

    with db_connect() as db:

        row = db.execute(
            """
            SELECT age_confirmed
            FROM users
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

    return bool(row and row["age_confirmed"] == 1)


def confirm_age(user_id):

    with db_connect() as db:

        db.execute(
            """
            INSERT INTO users (user_id, age_confirmed)
            VALUES (?, 1)

            ON CONFLICT(user_id)
            DO UPDATE SET age_confirmed = 1
            """,
            (user_id,)
        )

        db.commit()


def create_payment(
    user_id,
    username,
    package_key,
    package_name,
    amount,
    receipt_file_id
):

    with db_connect() as db:

        cursor = db.execute(
            """
            INSERT INTO payments (
                user_id,
                username,
                package_key,
                package_name,
                amount,
                receipt_file_id,
                status,
                created_at
            )

            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                user_id,
                username,
                package_key,
                package_name,
                amount,
                receipt_file_id,
                datetime.now(timezone.utc).isoformat()
            )
        )

        db.commit()

        return cursor.lastrowid


def get_payment(payment_id):

    with db_connect() as db:

        return db.execute(
            """
            SELECT *
            FROM payments
            WHERE id = ?
            """,
            (payment_id,)
        ).fetchone()


def process_payment(payment_id, admin_id, new_status):

    with db_connect() as db:

        cursor = db.execute(
            """
            UPDATE payments

            SET status = ?,
                processed_by = ?,
                processed_at = ?

            WHERE id = ?
            AND status = 'pending'
            """,
            (
                new_status,
                admin_id,
                datetime.now(timezone.utc).isoformat(),
                payment_id
            )
        )

        db.commit()

        return cursor.rowcount == 1


def mark_delivery_failed(payment_id):

    with db_connect() as db:

        db.execute(
            """
            UPDATE payments

            SET status = 'delivery_failed'

            WHERE id = ?
            AND status = 'approved'
            """,
            (payment_id,)
        )

        db.commit()


def retry_delivery(payment_id):

    with db_connect() as db:

        cursor = db.execute(
            """
            UPDATE payments

            SET status = 'approved'

            WHERE id = ?
            AND status = 'delivery_failed'
            """,
            (payment_id,)
        )

        db.commit()

        return cursor.rowcount == 1


# ==================================
# BOT
# ==================================

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML
    )
)

dp = Dispatcher(
    storage=MemoryStorage()
)


# ==================================
# FSM STATES
# ==================================

class PaymentStates(StatesGroup):

    waiting_for_receipt = State()


# ==================================
# KEYBOARDS
# ==================================

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(
                text="💸 ለመክፈል 💵"
            )
        ],
        [
            KeyboardButton(
                text="💋 VIP ለመቀላቀል 🔞"
            )
        ],
    ],
    resize_keyboard=True
)


def age_keyboard():

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ I am 18 or older",
                    callback_data="confirm_age"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ I am under 18",
                    callback_data="under_age"
                )
            ]
        ]
    )


def package_keyboard():

    buttons = []

    for key, package in PACKAGES.items():

        buttons.append([
            InlineKeyboardButton(
                text=(
                    f"{package['name']} — "
                    f"{package['price']:,} Birr"
                ),
                callback_data=f"package:{key}"
            )
        ])

    return InlineKeyboardMarkup(
        inline_keyboard=buttons
    )


def payment_keyboard():

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 Copy Telebirr Number",
                    copy_text=CopyTextButton(
                        text=TELEBIRR_NUMBER
                    )
                )
            ]
        ]
    )


def admin_keyboard(payment_id):

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ APPROVE",
                    callback_data=f"approve:{payment_id}"
                ),

                InlineKeyboardButton(
                    text="❌ REJECT",
                    callback_data=f"reject:{payment_id}"
                )
            ]
        ]
    )


def retry_keyboard(payment_id):

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔁 Retry VIP Link",
                    callback_data=f"retry:{payment_id}"
                )
            ]
        ]
    )


# ==================================
# AGE CHECK
# ==================================

async def require_age(message: Message):

    if age_is_confirmed(message.from_user.id):
        return True

    await message.answer(
        "🔞 <b>Adults Only — 18+</b>\n\n"
        "This service is strictly for adults aged 18 or older.\n"
        "Please confirm your age to continue.",
        reply_markup=age_keyboard()
    )

    return False


# ==================================
# START
# ==================================

@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):

    await state.clear()

    if not age_is_confirmed(message.from_user.id):

        await message.answer(
            "🔞 <b>Welcome!</b>\n\n"
            "This service is strictly for adults aged 18 or older.\n"
            "Please confirm your age to continue.",
            reply_markup=age_keyboard()
        )

        return

    await message.answer(
        "Welcome! Choose one of the buttons below.",
        reply_markup=main_keyboard
    )


# ==================================
# AGE CONFIRMATION
# ==================================

@dp.callback_query(F.data == "confirm_age")
async def confirm_age_handler(callback: CallbackQuery):

    confirm_age(callback.from_user.id)

    await callback.message.edit_text(
        "✅ Age confirmation received.\n\n"
        "You can now use the service."
    )

    await callback.message.answer(
        "Choose one of the buttons below.",
        reply_markup=main_keyboard
    )

    await callback.answer()


@dp.callback_query(F.data == "under_age")
async def under_age_handler(callback: CallbackQuery):

    await callback.message.edit_text(
        "❌ You cannot use this service because it is "
        "restricted to people aged 18 or older."
    )

    await callback.answer()


# ==================================
# SHOW VIP PACKAGES
# ==================================

@dp.message(F.text.in_({
    "💸 ለመክፈል 💵",
    "💋 VIP ለመቀላቀል 🔞"
}))
async def show_packages(message: Message):

    if not await require_age(message):
        return

    await message.answer(
        "💋 <b>የሀበሻ ቪዲዮዎችን ማየት ከፈለጉ፣</b>\n\n"
        "ከአራቱ ቻናሎች ውስጥ መቀላቀል የሚፈልጉትን ቻናል ይምረጡ።\n\n"
        "💰 ክፍያውን ከፈጸሙ በኋላ የቻናሉን መግቢያ ሊንክ ያገኛሉ።",
        reply_markup=package_keyboard()
    )


# ==================================
# PACKAGE SELECTION
# ==================================

@dp.callback_query(F.data.startswith("package:"))
async def package_selected(
    callback: CallbackQuery,
    state: FSMContext
):

    if not age_is_confirmed(callback.from_user.id):

        await callback.answer(
            "Please confirm your age first.",
            show_alert=True
        )

        return

    package_key = callback.data.split(":", 1)[1]

    package = PACKAGES.get(package_key)

    if not package:

        await callback.answer(
            "Invalid package.",
            show_alert=True
        )

        return

    if not package["link"]:

        await callback.answer(
            "This package is not configured yet.",
            show_alert=True
        )

        return

    await state.update_data(
        package_key=package_key
    )

    await state.set_state(
        PaymentStates.waiting_for_receipt
    )

    text = (
        f"💎 <b>{package['name']}</b>\n"
        f"💰 Amount: <b>{package['price']:,} Birr</b>\n\n"

        "📲 <b>Telebirr Payment Details</b>\n"

        f"Number: <code>{TELEBIRR_NUMBER}</code>\n"
        f"Account name: <b>{TELEBIRR_NAME}</b>\n\n"

        "1. Send the exact amount using Telebirr.\n"
        "2. Take a screenshot of your payment receipt.\n"
        "3. Send the screenshot here.\n\n"

        "⚠️ Your VIP link will be sent only after "
        "an admin verifies your payment."
    )

    await callback.message.answer(
        text,
        reply_markup=payment_keyboard()
    )

    await callback.answer()


# ==================================
# RECEIVE PAYMENT RECEIPT
# ==================================

@dp.message(
    PaymentStates.waiting_for_receipt,
    F.photo
)
async def receive_receipt(
    message: Message,
    state: FSMContext
):

    if not age_is_confirmed(message.from_user.id):

        await state.clear()

        await require_age(message)

        return

    data = await state.get_data()

    package_key = data.get("package_key")

    package = PACKAGES.get(package_key)

    if not package:

        await state.clear()

        await message.answer(
            "Please select your package again."
        )

        return

    receipt_file_id = message.photo[-1].file_id

    payment_id = create_payment(
        user_id=message.from_user.id,
        username=message.from_user.username or "",
        package_key=package_key,
        package_name=package["name"],
        amount=package["price"],
        receipt_file_id=receipt_file_id
    )

    await state.clear()

    caption = (
        "🧾 <b>NEW PAYMENT RECEIPT</b>\n\n"

        f"Payment ID: <code>#{payment_id}</code>\n"
        f"User ID: <code>{message.from_user.id}</code>\n"
        f"Username: @{message.from_user.username or 'No username'}\n"

        f"Package: <b>{package['name']}</b>\n"
        f"Amount: <b>{package['price']:,} Birr</b>\n"

        "Status: <b>PENDING</b>"
    )

    sent_count = 0

    for admin_id in ADMIN_IDS:

        try:

            await bot.send_photo(
                chat_id=admin_id,
                photo=receipt_file_id,
                caption=caption,
                reply_markup=admin_keyboard(payment_id)
            )

            sent_count += 1

        except Exception:

            logger.exception(
                "Could not notify admin %s",
                admin_id
            )

    if sent_count == 0:

        await message.answer(
            "⚠️ Your receipt was saved, but the admin team "
            "could not be notified. Please contact an admin."
        )

        return

    await message.answer(
        "✅ <b>Your payment receipt has been submitted.</b>\n\n"
        "Our admin team will verify the payment.\n"
        "Your VIP link will be sent after approval."
    )


@dp.message(PaymentStates.waiting_for_receipt)
async def receipt_must_be_photo(message: Message):

    await message.answer(
        "📸 Please send your payment receipt as a photo screenshot."
    )


# ==================================
# ADMIN APPROVE PAYMENT
# ==================================

@dp.callback_query(F.data.startswith("approve:"))
async def approve_payment(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:

        await callback.answer(
            "You are not authorized.",
            show_alert=True
        )

        return

    payment_id = int(callback.data.split(":")[1])

    payment = get_payment(payment_id)

    if not payment:

        await callback.answer(
            "Payment not found.",
            show_alert=True
        )

        return

    package = PACKAGES.get(payment["package_key"])

    if not package or not package["link"]:

        await callback.answer(
            "VIP link is missing from environment settings.",
            show_alert=True
        )

        return

    updated = process_payment(
        payment_id,
        callback.from_user.id,
        "approved"
    )

    if not updated:

        await callback.answer(
            "This payment has already been processed.",
            show_alert=True
        )

        return

    try:

        await bot.send_message(
            chat_id=payment["user_id"],

            text=(
                "🎉 <b>Your payment has been approved!</b>\n\n"

                f"Package: <b>{payment['package_name']}</b>\n"
                f"Amount: <b>{payment['amount']:,} Birr</b>\n\n"

                "🔗 <b>Your VIP invitation link:</b>\n"

                f"{package['link']}\n\n"

                "Please keep this link private."
            )
        )

        await callback.message.edit_caption(
            caption=(
                f"{callback.message.caption}\n\n"
                f"✅ APPROVED by admin {callback.from_user.id}"
            ),
            reply_markup=None
        )

        await callback.answer(
            "Payment approved and VIP link sent."
        )

    except Exception:

        logger.exception(
            "VIP link delivery failed for payment %s",
            payment_id
        )

        mark_delivery_failed(payment_id)

        await callback.message.answer(
            f"⚠️ Payment #{payment_id} was approved, "
            "but the VIP link could not be delivered.\n"
            "Use the retry button after checking the user's bot access.",
            reply_markup=retry_keyboard(payment_id)
        )

        await callback.answer(
            "Approved, but link delivery failed.",
            show_alert=True
        )


# ==================================
# ADMIN REJECT PAYMENT
# ==================================

@dp.callback_query(F.data.startswith("reject:"))
async def reject_payment(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:

        await callback.answer(
            "You are not authorized.",
            show_alert=True
        )

        return

    payment_id = int(callback.data.split(":")[1])

    payment = get_payment(payment_id)

    if not payment:

        await callback.answer(
            "Payment not found.",
            show_alert=True
        )

        return

    updated = process_payment(
        payment_id,
        callback.from_user.id,
        "rejected"
    )

    if not updated:

        await callback.answer(
            "This payment has already been processed.",
            show_alert=True
        )

        return

    try:

        await bot.send_message(
            chat_id=payment["user_id"],

            text=(
                "❌ <b>Your payment was not approved.</b>\n\n"

                "Please contact the admin team if you believe "
                "this decision was made by mistake."
            )
        )

    except Exception:

        logger.exception(
            "Could not notify user about rejected payment."
        )

    try:

        await callback.message.edit_caption(
            caption=(
                f"{callback.message.caption}\n\n"
                f"❌ REJECTED by admin {callback.from_user.id}"
            ),
            reply_markup=None
        )

    except Exception:

        pass

    await callback.answer(
        "Payment rejected."
    )


# ==================================
# RETRY VIP LINK DELIVERY
# ==================================

@dp.callback_query(F.data.startswith("retry:"))
async def retry_link(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:

        await callback.answer(
            "You are not authorized.",
            show_alert=True
        )

        return

    payment_id = int(callback.data.split(":")[1])

    payment = get_payment(payment_id)

    if not payment:

        await callback.answer(
            "Payment not found.",
            show_alert=True
        )

        return

    if payment["status"] != "delivery_failed":

        await callback.answer(
            "This payment is not awaiting delivery retry.",
            show_alert=True
        )

        return

    package = PACKAGES.get(payment["package_key"])

    if not package or not package["link"]:

        await callback.answer(
            "VIP link is not configured.",
            show_alert=True
        )

        return

    if not retry_delivery(payment_id):

        await callback.answer(
            "Could not retry this payment.",
            show_alert=True
        )

        return

    try:

        await bot.send_message(
            chat_id=payment["user_id"],

            text=(
                "🎉 <b>Your payment has been approved!</b>\n\n"

                f"Package: <b>{payment['package_name']}</b>\n"

                "🔗 Your VIP invitation link:\n"

                f"{package['link']}"
            )
        )

        await callback.message.edit_reply_markup(
            reply_markup=None
        )

        await callback.answer(
            "VIP link sent successfully."
        )

    except Exception:

        logger.exception(
            "Retry delivery failed for payment %s",
            payment_id
        )

        mark_delivery_failed(payment_id)

        await callback.answer(
            "Delivery failed again. Check whether the user has started the bot.",
            show_alert=True
        )


# ==================================
# CANCEL
# ==================================

@dp.message(Command("cancel"))
async def cancel_handler(
    message: Message,
    state: FSMContext
):

    await state.clear()

    await message.answer(
        "Your current process has been cancelled.",
        reply_markup=main_keyboard
    )


# ==================================
# MAIN
# ==================================

async def health(request):
    return web.Response(text="OK")


async def start_http_server():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", "10000"))
    try:
        await web.TCPSite(runner, "0.0.0.0", port).start()
    except BaseException:
        await runner.cleanup()
        raise
    logger.info("HTTP server listening on port %s", port)
    return runner


async def main():

    init_db()

    await bot.delete_webhook(
        drop_pending_updates=True
    )

    logger.info("Bot is starting...")

    runner = await start_http_server()
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()


if __name__ == "__main__":

    asyncio.run(main())