import warnings
warnings.filterwarnings("ignore")

from telegram.ext import Updater, MessageHandler, Filters, CallbackQueryHandler
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from datetime import datetime, timedelta

from appointment_logic import (
    get_available_slots,
    save_booking,
    get_all_future_bookings_by_mobile,
    delete_booking_by_id
)

TOKEN = "8001451721:AAFCp7tgvkZL_Ywmwx--s7yyoilPBpkIgto"
user_state = {}

# ================= ISSUE =================
def start_booking(update):
    keyboard = [
        [InlineKeyboardButton("Oil Change", callback_data="issue_oil_change")],
        [InlineKeyboardButton("Brake Issue", callback_data="issue_brake_issue")],
        [InlineKeyboardButton("Engine Issue", callback_data="issue_engine_issue")],
        [InlineKeyboardButton("General Check", callback_data="issue_general_check")]
    ]
    update.message.reply_text(
        "🚗 *Select issue:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# ================= DATE (SUNDAY SKIPPED) =================
def send_date_buttons(query, user_id):
    keyboard = []
    today = datetime.now().date()

    days_added = 0
    offset = 0

    while days_added < 7:
        d = today + timedelta(days=offset)

        if d.weekday() == 6:  # Sunday skip
            offset += 1
            continue

        label = "Today" if d == today else d.strftime("%d %b")
        keyboard.append([
            InlineKeyboardButton(label, callback_data=f"date_{d}")
        ])

        days_added += 1
        offset += 1

    user_state[user_id]["step"] = "date"
    query.message.reply_text(
        "📅 *Select date:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# ================= SLOTS =================
def send_slot_buttons(query, user_id):
    date = user_state[user_id]["date"]
    slots = get_available_slots(date)

    if not slots:
        query.message.reply_text("❌ No slots available.")
        return

    keyboard = [
        [InlineKeyboardButton(f"{s[0]} - {s[1]}", callback_data=f"slot_{s[0]}_{s[1]}")]
        for s in slots
    ]

    user_state[user_id]["step"] = "slot"
    query.message.reply_text(
        "⏰ *Select time slot:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# ================= FUEL =================
def fuel_buttons(update):
    keyboard = [
        [InlineKeyboardButton("Petrol", callback_data="fuel_petrol")],
        [InlineKeyboardButton("Diesel", callback_data="fuel_diesel")],
        [InlineKeyboardButton("CNG", callback_data="fuel_cng")],
        [InlineKeyboardButton("EV", callback_data="fuel_ev")]
    ]
    update.message.reply_text(
        "⛽ *Select fuel type:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

# ================= TEXT HANDLER =================
def handle_message(update, context):
    text = update.message.text.upper()
    user_id = update.message.chat_id

    # BOOK
    if text == "BOOK":
        user_state[user_id] = {"step": "issue"}
        start_booking(update)
        return

    # MY BOOKINGS
    if text in ("MY BOOKINGS", "MYBOOKINGS"):
        user_state[user_id] = {"step": "my_mobile"}
        update.message.reply_text("📞 Enter your mobile number:")
        return

    if user_id not in user_state:
        update.message.reply_text(
            "Type *BOOK* or *MY BOOKINGS*",
            parse_mode="Markdown"
        )
        return

    step = user_state[user_id]["step"]

    # MY BOOKINGS → MOBILE
    if step == "my_mobile":
        mobile = update.message.text.strip()

        if not mobile.isdigit() or len(mobile) != 10:
            update.message.reply_text("❌ Enter valid 10-digit mobile number")
            return

        bookings = get_all_future_bookings_by_mobile(mobile)
        if not bookings:
            update.message.reply_text("❌ No bookings found.")
            user_state.pop(user_id, None)
            return

        keyboard = []
        for b in bookings:
            bid, d, st, et, issue = b
            keyboard.append([
                InlineKeyboardButton(
                    f"{d} | {st}-{et} | {issue.replace('_',' ').title()}",
                    callback_data=f"manage_{bid}"
                )
            ])

        user_state[user_id]["mobile"] = mobile
        user_state[user_id]["step"] = "manage_existing"
        update.message.reply_text(
            "📋 *Your Bookings:*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return

    # NAME
    if step == "name":
        user_state[user_id]["name"] = update.message.text
        user_state[user_id]["step"] = "mobile"
        update.message.reply_text("📞 Enter mobile number:")
        return

    # MOBILE (BOOK FLOW + DUPLICATE WARNING)
    if step == "mobile":
        mobile = update.message.text.strip()

        if not mobile.isdigit() or len(mobile) != 10:
            update.message.reply_text("❌ Enter valid 10-digit mobile number")
            return

        bookings = get_all_future_bookings_by_mobile(mobile)

        if bookings:
            keyboard = []

            for b in bookings:
                bid, d, st, et, issue = b
                keyboard.append([
                    InlineKeyboardButton(
                        f"{d} | {st}-{et} | {issue.replace('_',' ').title()}",
                        callback_data=f"manage_{bid}"
                    )
                ])

            keyboard.append([
                InlineKeyboardButton("➕ Book New Slot", callback_data="continue_booking")
            ])

            user_state[user_id]["mobile"] = mobile
            user_state[user_id]["step"] = "manage_existing"

            update.message.reply_text(
                "⚠️ *You already have booking(s).* \n\n"
                "Select a booking to manage or book a new slot:",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown"
            )
            return

        user_state[user_id]["mobile"] = mobile
        user_state[user_id]["step"] = "car"
        update.message.reply_text("🚘 Enter car name:")
        return

    # CAR
    if step == "car":
        user_state[user_id]["car"] = update.message.text
        user_state[user_id]["step"] = "fuel"
        fuel_buttons(update)
        return

# ================= CALLBACK HANDLER =================
def handle_callback(update, context):
    query = update.callback_query
    user_id = query.message.chat_id
    data = query.data
    query.answer()

    # MANAGE EXISTING
    if data.startswith("manage_"):
        booking_id = int(data.replace("manage_", ""))
        user_state[user_id]["booking_id"] = booking_id

        keyboard = [
            [InlineKeyboardButton("❌ Cancel", callback_data="cancel_booking")],
            [InlineKeyboardButton("🔄 Reschedule", callback_data="reschedule_booking")]
        ]

        query.message.reply_text(
            "What do you want to do with this booking?",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    if data == "cancel_booking":
        delete_booking_by_id(user_state[user_id]["booking_id"])
        query.message.reply_text("❌ Booking cancelled. Slot is now available.")
        user_state.pop(user_id, None)
        return

    if data == "reschedule_booking":
        delete_booking_by_id(user_state[user_id]["booking_id"])
        user_state[user_id] = {"step": "issue"}
        query.message.reply_text("🔄 Please select new slot.")
        start_booking(query)
        return

    if data == "continue_booking":
        user_state[user_id]["step"] = "car"
        query.message.reply_text("🚘 Enter car name:")
        return

    # ISSUE
    if data.startswith("issue_"):
        user_state[user_id]["issue"] = data.replace("issue_", "")
        send_date_buttons(query, user_id)

    # DATE
    elif data.startswith("date_"):
        user_state[user_id]["date"] = data.replace("date_", "")
        send_slot_buttons(query, user_id)

    # SLOT
    elif data.startswith("slot_"):
        _, st, et = data.split("_")
        user_state[user_id]["start"] = st
        user_state[user_id]["end"] = et
        user_state[user_id]["step"] = "name"
        query.message.reply_text("👤 Enter your name:")

    # FUEL + SAVE
    elif data.startswith("fuel_"):
        user_state[user_id]["fuel"] = data.replace("fuel_", "")
        save_booking(user_state[user_id])

        msg = (
            "✅ *Appointment Confirmed* 🚗\n\n"
            f"{user_state[user_id]['name']}, your slot is booked!\n\n"
            f"📅 *Date:* {user_state[user_id]['date']}\n"
            f"⏰ *Time:* {user_state[user_id]['start']} - {user_state[user_id]['end']}\n"
            f"🛠 *Issue:* {user_state[user_id]['issue'].replace('_',' ').title()}\n"
            f"🚘 *Car:* {user_state[user_id]['car']} ({user_state[user_id]['fuel'].upper()})\n"
            f"📞 *Mobile:* {user_state[user_id]['mobile']}\n\n"
            "Thank you for choosing our workshop 🙏"
        )

        query.message.reply_text(msg, parse_mode="Markdown")
        user_state.pop(user_id, None)

# ================= MAIN =================
def main():
    print("🚀 Bot running...")
    updater = Updater(TOKEN, use_context=True)
    dp = updater.dispatcher
    dp.add_handler(MessageHandler(Filters.text & ~Filters.command, handle_message))
    dp.add_handler(CallbackQueryHandler(handle_callback))
    updater.start_polling()
    updater.idle()

if __name__ == "__main__":
    main()
