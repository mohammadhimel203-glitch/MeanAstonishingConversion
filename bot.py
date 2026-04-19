import telebot
from telebot import types
import os

TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
ADMIN_CHAT_ID = os.environ.get('ADMIN_CHAT_ID')

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set.")

if not ADMIN_CHAT_ID:
    raise ValueError("ADMIN_CHAT_ID environment variable is not set.")

bot = telebot.TeleBot(TOKEN)

order_data = {}

def send_main_menu(chat_id, text="আপনাকে কীভাবে সাহায্য করতে পারি?"):
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    btn_new = types.KeyboardButton("🛍️ New Order")
    btn_track = types.KeyboardButton("🚚 Track Order")
    btn_contact = types.KeyboardButton("📞 Contact Admin")
    markup.add(btn_new, btn_track, btn_contact)
    bot.send_message(chat_id, text, reply_markup=markup)


@bot.message_handler(commands=['start'])
def start(message):
    send_main_menu(
        message.chat.id,
        "🔥 **Aozora Fashion**-এ স্বাগতম!\nনিচের মেনু থেকে অপশন বেছে নিন:"
    )


@bot.message_handler(commands=['myid'])
def my_id(message):
    bot.send_message(
        message.chat.id,
        f"🆔 আপনার Telegram Numeric Chat ID:\n`{message.chat.id}`\n\nএই নম্বরটি কপি করে ADMIN\\_CHAT\\_ID হিসেবে সেট করুন।",
        parse_mode="Markdown"
    )


def send_product_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    item1 = types.InlineKeyboardButton("T-Shirt (৳৫০০)", callback_data='T-Shirt')
    item2 = types.InlineKeyboardButton("Hoodie (৳৯০০)", callback_data='Hoodie')
    item3 = types.InlineKeyboardButton("Oversized Tee (৳৭০০)", callback_data='Oversized-Tee')
    markup.add(item1, item2, item3)
    bot.send_message(
        chat_id,
        "🛍️ আপনার ব্র্যান্ডের জন্য প্রোডাক্ট বেছে নিন:",
        reply_markup=markup,
        parse_mode="Markdown"
    )


@bot.message_handler(func=lambda m: m.text == "🛍️ New Order")
def new_order(message):
    order_data.pop(message.chat.id, None)
    send_product_menu(message.chat.id)


@bot.message_handler(func=lambda m: m.text == "🚚 Track Order")
def track_order(message):
    bot.send_message(
        message.chat.id,
        "🚚 আপনার অর্ডার বর্তমানে **Hamlet Fashion** টিম দ্বারা রিভিউ করা হচ্ছে।\n\nআমাদের প্রতিনিধি শীঘ্রই আপনার সাথে যোগাযোগ করবে। 😊",
        parse_mode="Markdown"
    )


@bot.message_handler(func=lambda m: m.text == "📞 Contact Admin")
def contact_admin(message):
    bot.send_message(
        message.chat.id,
        "📞 আমাদের সাথে যোগাযোগ করতে Telegram-এ মেসেজ করুন: @himelian_hamlet"
    )


@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    chat_id = call.message.chat.id
    order_data[chat_id] = {'product': call.data}

    bot.answer_callback_query(call.id)
    bot.send_message(
        chat_id,
        f"✅ আপনি **{call.data}** বেছে নিয়েছেন।\n\nএবার আপনার ব্র্যান্ডের **ডিজাইনটি (Image/PNG)** ফাইল হিসেবে পাঠান।",
        parse_mode="Markdown"
    )


@bot.message_handler(content_types=['photo'])
def handle_design(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        bot.send_message(chat_id, "আগে 🛍️ New Order বাটনে ক্লিক করে প্রোডাক্ট সিলেক্ট করুন।")
        return

    file_info = bot.get_file(message.photo[-1].file_id)
    downloaded_file = bot.download_file(file_info.file_path)

    file_name = f"design_{chat_id}.jpg"
    with open(file_name, 'wb') as f:
        f.write(downloaded_file)

    order_data[chat_id]['design_file'] = file_name
    order_data[chat_id]['file_id'] = message.photo[-1].file_id

    bot.send_message(chat_id, "🎨 ডিজাইন পেয়েছি! এবার আপনার ডেলিভারি ঠিকানা এবং ফোন নম্বরটি দিন।")
    bot.register_next_step_handler(message, process_order)


def process_order(message):
    chat_id = message.chat.id

    if chat_id not in order_data:
        send_main_menu(chat_id)
        return

    contact_info = message.text
    product = order_data[chat_id]['product']
    file_id = order_data[chat_id].get('file_id')
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID: {chat_id}"

    order_data[chat_id]['contact_info'] = contact_info
    order_data[chat_id]['username'] = username

    summary = (
        f"📋 **অর্ডার সামারি**\n"
        f"━━━━━━━━━━━━━━\n"
        f"🛍 প্রোডাক্ট: {product}\n"
        f"📍 কন্টাক্ট ডিটেইলস: {contact_info}\n"
        f"━━━━━━━━━━━━━━\n"
        f"💰 এখন আপনার **বিকাশ ট্রানজেকশন আইডি** পাঠান।\n"
        f"বিকাশ নম্বর: **01XXXXXXXXX**"
    )
    bot.send_message(chat_id, summary, parse_mode="Markdown")
    bot.register_next_step_handler(message, process_payment, file_id, product, contact_info, username)


def process_payment(message, file_id, product, contact_info, username):
    chat_id = message.chat.id
    trx_id = message.text

    bot.send_message(
        chat_id,
        "✅ পেমেন্ট ডিটেইলস পেয়েছি! আপনার অর্ডার কনফার্ম হয়েছে। আমাদের টিম শীঘ্রই আপনাকে কল করবে। 😊"
    )

    order_data.pop(chat_id, None)

    send_main_menu(chat_id, "নতুন কিছু করতে নিচের মেনু ব্যবহার করুন:")

    admin_text = (
        f"🆕 **নতুন অর্ডার এসেছে!**\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 কাস্টমার: {username}\n"
        f"🛍 প্রোডাক্ট: {product}\n"
        f"📍 কন্টাক্ট ডিটেইলস: {contact_info}\n"
        f"💳 বিকাশ ট্রানজেকশন আইডি: {trx_id}\n"
        f"━━━━━━━━━━━━━━"
    )

    try:
        if file_id:
            bot.send_photo(ADMIN_CHAT_ID, file_id, caption=admin_text, parse_mode="Markdown")
        else:
            bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="Markdown")
    except Exception as e:
        print(f"Admin notification failed: {e}")


@bot.message_handler(func=lambda message: True)
def fallback(message):
    send_main_menu(message.chat.id)


print("Bot is running...")
bot.infinity_polling()
