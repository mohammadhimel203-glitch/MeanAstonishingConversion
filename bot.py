import os
import telebot
from telebot import types

API_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')

if not API_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set.")

bot = telebot.TeleBot(API_TOKEN)

products = ["T-Shirt", "Hoodie", "Oversized Tee"]

@bot.message_handler(commands=['start'])
def start(message):
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    for p in products:
        markup.add(types.KeyboardButton(p))
    bot.send_message(message.chat.id, "আপনার ব্র্যান্ডের জন্য প্রোডাক্ট বেছে নিন:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text in products)
def product_selected(message):
    bot.send_message(
        message.chat.id,
        f"আপনি {message.text} পছন্দ করেছেন। এখন আপনার ডিজাইনটি (PNG/JPG) ফাইল হিসেবে পাঠান।"
    )

@bot.message_handler(content_types=['photo', 'document'])
def handle_design(message):
    bot.reply_to(
        message,
        "ডিজাইনটি পেয়েছি! আমাদের টিম এটি রিভিউ করে পেমেন্ট লিঙ্ক পাঠাবে।"
    )

print("Bot is running...")
bot.polling(none_stop=True)
