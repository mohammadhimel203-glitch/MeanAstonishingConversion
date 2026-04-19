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

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    item1 = types.InlineKeyboardButton("T-Shirt (৳৫০০)", callback_data='T-Shirt')
    item2 = types.InlineKeyboardButton("Hoodie (৳৯০০)", callback_data='Hoodie')
    item3 = types.InlineKeyboardButton("Oversized Tee (৳৭০০)", callback_data='Oversized-Tee')
    markup.add(item1, item2, item3)

    bot.send_message(
        message.chat.id,
        "🔥 **Aozora Fashion**-এ স্বাগতম!\nআপনার ব্র্যান্ডের জন্য প্রোডাক্ট বেছে নিন:",
        reply_markup=markup,
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    chat_id = call.message.chat.id
    order_data[chat_id] = {'product': call.data}

    bot.answer_callback_query(call.id)
    bot.send_message(
        chat_id,
        f"✅ আপনি **{call.data}** বেছে নিয়েছেন।\n\nএবার আপনার ব্র্যান্ডের **ডিজাইনটি (Image/PNG)** ফাইল হিসেবে পাঠান।"
    )

@bot.message_handler(content_types=['photo'])
def handle_design(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        bot.send_message(chat_id, "আগে /start দিয়ে প্রোডাক্ট সিলেক্ট করুন।")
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
    contact_info = message.text
    product = order_data[chat_id]['product']
    file_id = order_data[chat_id].get('file_id')
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID: {chat_id}"

    summary = (
        f"📋 **অর্ডার রিকোয়েস্ট জমা হয়েছে**\n"
        f"━━━━━━━━━━━━━━\n"
        f"🛍 প্রোডাক্ট: {product}\n"
        f"📍 কন্টাক্ট ডিটেইলস: {contact_info}\n"
        f"━━━━━━━━━━━━━━\n"
        f"ধন্যবাদ! আপনার অর্ডার প্রিভিউ করে আমাদের প্রতিনিধি আপনাকে খুব দ্রুত কল করবে এবং পেমেন্ট ডিটেইলস জানিয়ে দিবে। 😊"
    )
    bot.send_message(chat_id, summary, parse_mode="Markdown")

    admin_text = (
        f"🆕 **নতুন অর্ডার এসেছে!**\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 কাস্টমার: {username}\n"
        f"🛍 প্রোডাক্ট: {product}\n"
        f"📍 কন্টাক্ট ডিটেইলস: {contact_info}\n"
        f"━━━━━━━━━━━━━━"
    )

    try:
        if file_id:
            bot.send_photo(
                ADMIN_CHAT_ID,
                file_id,
                caption=admin_text,
                parse_mode="Markdown"
            )
        else:
            bot.send_message(ADMIN_CHAT_ID, admin_text, parse_mode="Markdown")
    except Exception as e:
        print(f"Admin notification failed: {e}")

print("Bot is running...")
bot.infinity_polling()
