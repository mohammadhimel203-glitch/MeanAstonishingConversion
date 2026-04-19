import telebot
from telebot import types
import os

TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set.")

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
        f"✅ আপনি **{call.data}** বেছে নিয়েছেন।\n\nএবার আপনার ব্র্যান্ডের **ডিজাইনটি (Image/PNG)** ফাইল হিসেবে পাঠান।",
        parse_mode="Markdown"
    )

@bot.message_handler(content_types=['photo'])
def handle_design(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        bot.send_message(chat_id, "আগে /start দিয়ে প্রোডাক্ট সিলেক্ট করুন।")
        return

    file_info = bot.get_file(message.photo[-1].file_id)
    downloaded_file = bot.download_file(file_info.file_path)

    with open(f"design_{chat_id}.jpg", 'wb') as f:
        f.write(downloaded_file)

    bot.send_message(chat_id, "🎨 ডিজাইন পেয়েছি! এবার আপনার ডেলিভারি ঠিকানা এবং ফোন নম্বর দিন।")
    bot.register_next_step_handler(message, process_order)

def process_order(message):
    chat_id = message.chat.id
    address = message.text
    product = order_data[chat_id]['product']

    summary = (
        f"📋 **অর্ডার সামারি**\n"
        f"━━━━━━━━━━━━━━\n"
        f"🛍 প্রোডাক্ট: {product}\n"
        f"📍 ঠিকানা: {address}\n"
        f"💰 পেমেন্ট: বিকাশ (০১৭XXXXXXXX)\n"
        f"━━━━━━━━━━━━━━\n"
        f"টাকা পাঠানোর পর ট্রানজেকশন আইডি এখানে লিখুন।"
    )
    bot.send_message(chat_id, summary, parse_mode="Markdown")

print("Bot is running...")
bot.infinity_polling()
