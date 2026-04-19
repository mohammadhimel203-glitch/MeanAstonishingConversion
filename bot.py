import telebot
from telebot import types
import os
import re
from database import (
    init_db, get_or_create_user, get_wallet_balance, credit_wallet,
    adjust_wallet, create_order, get_order, get_user_orders, get_user_returns,
    get_active_orders, update_order_status, create_withdrawal, get_user_stats,
    add_product, get_all_products, get_product, deactivate_product,
    get_all_users, get_platform_stats, update_product_price
)

TOKEN       = os.environ.get('TELEGRAM_BOT_TOKEN')
ADMIN_CHAT_ID = os.environ.get('ADMIN_CHAT_ID')

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN is not set.")
if not ADMIN_CHAT_ID:
    raise ValueError("ADMIN_CHAT_ID is not set.")

init_db()
bot = telebot.TeleBot(TOKEN)

# ─── Pricing ────────────────────────────────────────────────────────────────
BASE_PRICES = {
    'T-Shirt': 500,
    'Hoodie': 900,
    'Oversized-Tee': 700,
}
SIZE_EXTRA = {'S': 0, 'M': 0, 'L': 0, 'XL': 50, 'XXL': 100}
PRINT_SIZE_EXTRA = {'Pocket Size': 0, 'A4': 50, 'A3': 100}
DELIVERY_CHARGES = {'Inside Dhaka': 80, 'Outside Dhaka': 150}
COLORS = ['Black', 'White', 'Maroon', 'Navy Blue', 'Royal Blue']
STATUSES = ['Processing', 'Shipped', 'Delivered', 'Returned']
STATUS_EMOJI = {
    'Pending': '🕐', 'Processing': '⚙️',
    'Shipped': '🚚', 'Delivered': '✅', 'Returned': '↩️'
}

order_data = {}
admin_add_product_data = {}   # temp state for /addproduct flow
admin_broadcast_pending = set()
admin_wallet_state = {}       # temp state for wallet adjust flow


# ─── Helpers ─────────────────────────────────────────────────────────────────
def is_admin(chat_id):
    return str(chat_id) == str(ADMIN_CHAT_ID)


def send_admin_home(chat_id, text="🛡 **Super Admin Panel**\nআপনি কী করতে চান?"):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("➕ Add Product", callback_data="adm_addproduct"),
        types.InlineKeyboardButton("📂 Product List", callback_data="adm_products"),
        types.InlineKeyboardButton("📝 Active Orders", callback_data="adm_orders"),
        types.InlineKeyboardButton("💰 Wallet Adjust", callback_data="adm_wallet"),
        types.InlineKeyboardButton("📢 Broadcast", callback_data="adm_broadcast"),
        types.InlineKeyboardButton("📊 Stats", callback_data="adm_stats"),
    )
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="Markdown")


def extract_user_id_from_message(message):
    """Try to pull a numeric user/chat ID from a bot message text/caption."""
    text = (message.caption or message.text or "")
    m = re.search(r'User ID.*?`(\d{5,})`', text)
    if m:
        return int(m.group(1))
    m = re.search(r'user.*?(\d{7,})', text, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r'`(\d{7,})`', text)
    if m:
        return int(m.group(1))
    return None


def send_main_menu(chat_id, text="আপনাকে কীভাবে সাহায্য করতে পারি?"):
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add(
        types.KeyboardButton("🛍️ Shop"),
        types.KeyboardButton("📂 Product Catalog"),
        types.KeyboardButton("💰 Wallet"),
        types.KeyboardButton("📦 My Orders"),
        types.KeyboardButton("🚚 Track"),
        types.KeyboardButton("📊 Sales Report"),
        types.KeyboardButton("📞 Support"),
    )
    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="Markdown")


def calc_unit_price(product, size, print_size, base_price=None):
    bp = base_price if base_price is not None else BASE_PRICES.get(product, 0)
    return bp + SIZE_EXTRA[size] + PRINT_SIZE_EXTRA[print_size]


def order_summary_text(data, unit_price, delivery, total):
    return (
        f"📋 **অর্ডার সামারি**\n"
        f"━━━━━━━━━━━━━━\n"
        f"🛍 প্রোডাক্ট   : {data['product']}\n"
        f"🎨 রঙ          : {data['color']}\n"
        f"📐 সাইজ        : {data['size']}\n"
        f"🖨 প্রিন্ট সাইজ: {data['print_size']}\n"
        f"🔢 পরিমাণ      : {data['quantity']} পিস\n"
        f"📦 ডেলিভারি    : {data['delivery_zone']}\n"
        f"━━━━━━━━━━━━━━\n"
        f"💵 ইউনিট মূল্য : ৳{unit_price}\n"
        f"🚚 ডেলিভারি চার্জ: ৳{delivery}\n"
        f"💰 **মোট মূল্য : ৳{total}**\n"
        f"━━━━━━━━━━━━━━"
    )


def notify_admin(data, order_id, username, unit_price, delivery, total):
    sale  = data.get('sale_price', 0)
    profit = data.get('profit', 0)
    text = (
        f"🆕 **নতুন অর্ডার #{order_id}**\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 ভেন্ডর    : {username}\n"
        f"🛍 প্রোডাক্ট : {data['product']}\n"
        f"🎨 রঙ        : {data['color']}\n"
        f"📐 সাইজ      : {data['size']}\n"
        f"🖨 প্রিন্ট   : {data['print_size']}\n"
        f"🔢 পরিমাণ    : {data['quantity']}\n"
        f"📦 ডেলিভারি  : {data['delivery_zone']}\n"
        f"📍 কন্টাক্ট  : {data['contact_info']}\n"
        f"💳 bKash TRX : {data['trx_id']}\n"
        f"━━━━━━━━━━━━━━\n"
        f"💵 বেজ মূল্য : ৳{total}\n"
        f"🏷 সেল মূল্য : ৳{sale}\n"
        f"📈 প্রফিট    : ৳{profit}\n"
        f"━━━━━━━━━━━━━━"
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    for s in STATUSES:
        markup.add(types.InlineKeyboardButton(
            f"{STATUS_EMOJI.get(s, '')} {s}",
            callback_data=f"upd_{order_id}_{s}"
        ))
    try:
        if data.get('design_file_id'):
            bot.send_photo(ADMIN_CHAT_ID, data['design_file_id'],
                           caption=text, parse_mode="Markdown", reply_markup=markup)
        else:
            bot.send_message(ADMIN_CHAT_ID, text, parse_mode="Markdown", reply_markup=markup)
    except Exception as e:
        print(f"Admin notify failed: {e}")


# ─── /start & /myid ──────────────────────────────────────────────────────────
@bot.message_handler(commands=['start'])
def start(message):
    chat_id = message.chat.id
    username = message.from_user.username or message.from_user.first_name
    get_or_create_user(chat_id, username)
    send_main_menu(
        chat_id,
        f"🔥 **Hamlet Fashion**-এ স্বাগতম, {message.from_user.first_name}!\nনিচের মেনু থেকে অপশন বেছে নিন:"
    )


@bot.message_handler(commands=['myid'])
def my_id(message):
    bot.send_message(
        message.chat.id,
        f"🆔 আপনার Numeric Chat ID:\n`{message.chat.id}`",
        parse_mode="Markdown"
    )


# ─── Admin Panel ─────────────────────────────────────────────────────────────
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if not is_admin(message.chat.id):
        bot.send_message(message.chat.id, "⛔ আপনি এই কমান্ড ব্যবহার করতে পারবেন না।")
        return
    send_admin_home(message.chat.id)


@bot.message_handler(commands=['credit'])
def admin_credit(message):
    if str(message.chat.id) != str(ADMIN_CHAT_ID):
        bot.send_message(message.chat.id, "⛔ অনুমতি নেই।")
        return
    parts = message.text.split()
    if len(parts) != 3:
        bot.send_message(message.chat.id, "ব্যবহার: /credit <chat_id> <amount>")
        return
    try:
        target_id = int(parts[1])
        amount = float(parts[2])
        credit_wallet(target_id, amount)
        bot.send_message(message.chat.id, f"✅ ৳{amount} ক্রেডিট করা হয়েছে → `{target_id}`", parse_mode="Markdown")
        bot.send_message(target_id, f"💰 আপনার ওয়ালেটে ৳{amount} যোগ হয়েছে!")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error: {e}")


@bot.message_handler(commands=['adjust'])
def admin_adjust(message):
    if str(message.chat.id) != str(ADMIN_CHAT_ID):
        bot.send_message(message.chat.id, "⛔ অনুমতি নেই।")
        return
    parts = message.text.split(None, 3)
    if len(parts) < 3:
        bot.send_message(
            message.chat.id,
            "ব্যবহার: `/adjust <user_id> <amount> [কারণ]`\n"
            "উদাহরণ:\n"
            "`/adjust 123456789 200 রিটার্ন বোনাস`\n"
            "`/adjust 123456789 -100 জরিমানা`",
            parse_mode="Markdown"
        )
        return
    try:
        target_id = int(parts[1])
        amount    = float(parts[2])
        reason    = parts[3] if len(parts) == 4 else "Manual adjustment"
        new_balance = adjust_wallet(target_id, amount, message.chat.id, reason)
        action = "যোগ" if amount >= 0 else "কাটা"
        bot.send_message(
            message.chat.id,
            f"✅ ৳{abs(amount):.0f} {action} হয়েছে → `{target_id}`\n"
            f"কারণ: {reason}\n"
            f"নতুন ব্যালেন্স: ৳{new_balance:.2f}",
            parse_mode="Markdown"
        )
        try:
            emoji = "💰" if amount >= 0 else "💸"
            bot.send_message(
                target_id,
                f"{emoji} **ওয়ালেট আপডেট**\n"
                f"{'যোগ' if amount >= 0 else 'কাটা'} হয়েছে: ৳{abs(amount):.0f}\n"
                f"কারণ: {reason}\n"
                f"বর্তমান ব্যালেন্স: ৳{new_balance:.2f}",
                parse_mode="Markdown"
            )
        except Exception:
            pass
    except ValueError:
        bot.send_message(message.chat.id, "❌ সঠিক user_id ও amount দিন।")


@bot.message_handler(commands=['addproduct'])
def admin_add_product(message):
    if str(message.chat.id) != str(ADMIN_CHAT_ID):
        bot.send_message(message.chat.id, "⛔ অনুমতি নেই।")
        return
    admin_add_product_data[message.chat.id] = {}
    msg = bot.send_message(message.chat.id, "📝 নতুন প্রোডাক্টের **নাম** লিখুন:", parse_mode="Markdown")
    bot.register_next_step_handler(msg, ap_get_name)


def ap_get_name(message):
    admin_add_product_data[message.chat.id]['name'] = message.text.strip()
    msg = bot.send_message(message.chat.id, "📁 **ক্যাটাগরি** লিখুন (যেমন: T-Shirt, Hoodie):", parse_mode="Markdown")
    bot.register_next_step_handler(msg, ap_get_category)


def ap_get_category(message):
    admin_add_product_data[message.chat.id]['category'] = message.text.strip()
    msg = bot.send_message(message.chat.id, "💵 **বেজ মূল্য** লিখুন (সংখ্যায়):", parse_mode="Markdown")
    bot.register_next_step_handler(msg, ap_get_price)


def ap_get_price(message):
    try:
        price = float(message.text.strip())
        admin_add_product_data[message.chat.id]['base_price'] = price
        msg = bot.send_message(
            message.chat.id,
            "🖼 প্রোডাক্টের **ছবি** পাঠান।\nছবি না থাকলে /skip লিখুন।",
            parse_mode="Markdown"
        )
        bot.register_next_step_handler(msg, ap_get_image)
    except ValueError:
        msg = bot.send_message(message.chat.id, "❌ সংখ্যায় লিখুন (যেমন: 500)")
        bot.register_next_step_handler(msg, ap_get_price)


def ap_get_image(message):
    chat_id = message.chat.id
    d = admin_add_product_data.get(chat_id, {})
    image_file_id = None
    if message.photo:
        image_file_id = message.photo[-1].file_id
    elif message.text and message.text.strip() == '/skip':
        image_file_id = None
    else:
        msg = bot.send_message(chat_id, "ছবি পাঠান অথবা /skip লিখুন।")
        bot.register_next_step_handler(msg, ap_get_image)
        return

    product_id = add_product(
        name=d['name'],
        category=d['category'],
        base_price=d['base_price'],
        image_file_id=image_file_id
    )
    admin_add_product_data.pop(chat_id, None)
    bot.send_message(
        chat_id,
        f"✅ **প্রোডাক্ট যোগ হয়েছে!**\n"
        f"🆔 ID: `{product_id}`\n"
        f"🏷 নাম: {d['name']}\n"
        f"📁 ক্যাটাগরি: {d['category']}\n"
        f"💵 বেজ মূল্য: ৳{d['base_price']:.0f}",
        parse_mode="Markdown"
    )


@bot.message_handler(commands=['removeproduct'])
def admin_remove_product(message):
    if not is_admin(message.chat.id):
        bot.send_message(message.chat.id, "⛔ অনুমতি নেই।")
        return
    parts = message.text.split()
    if len(parts) != 2:
        bot.send_message(message.chat.id, "ব্যবহার: `/removeproduct <product_id>`", parse_mode="Markdown")
        return
    try:
        product_id = int(parts[1])
        p = get_product(product_id)
        if not p:
            bot.send_message(message.chat.id, "❌ প্রোডাক্ট পাওয়া যায়নি।")
            return
        deactivate_product(product_id)
        bot.send_message(message.chat.id, f"✅ **{p[1]}** ক্যাটালগ থেকে সরানো হয়েছে।", parse_mode="Markdown")
    except ValueError:
        bot.send_message(message.chat.id, "❌ সঠিক product ID দিন।")


@bot.message_handler(commands=['pay'])
def admin_pay(message):
    if not is_admin(message.chat.id):
        return
    parts = message.text.split()
    # Usage: /pay <user_id> <amount>  OR  /pay <amount>  when replying to a user message
    if len(parts) == 3:
        try:
            target_id = int(parts[1])
            amount = float(parts[2])
        except ValueError:
            bot.send_message(message.chat.id, "ব্যবহার: `/pay <user_id> <amount>`", parse_mode="Markdown")
            return
    elif len(parts) == 2 and message.reply_to_message:
        target_id = extract_user_id_from_message(message.reply_to_message)
        if not target_id:
            bot.send_message(message.chat.id, "❌ Reply করা মেসেজ থেকে User ID পাওয়া যায়নি।")
            return
        try:
            amount = float(parts[1])
        except ValueError:
            bot.send_message(message.chat.id, "❌ সঠিক amount দিন।")
            return
    else:
        bot.send_message(message.chat.id, "ব্যবহার: `/pay <user_id> <amount>` অথবা কোনো মেসেজে reply করে `/pay <amount>`", parse_mode="Markdown")
        return
    credit_wallet(target_id, amount)
    bot.send_message(message.chat.id, f"✅ `{target_id}` → **৳{amount:.0f}** যোগ হয়েছে।\n💰 নতুন ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}", parse_mode="Markdown")
    try:
        bot.send_message(target_id, f"💰 আপনার ওয়ালেটে **৳{amount:.0f}** যোগ হয়েছে!\n💼 বর্তমান ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}", parse_mode="Markdown")
    except Exception:
        pass


@bot.message_handler(commands=['deduct'])
def admin_deduct(message):
    if not is_admin(message.chat.id):
        return
    parts = message.text.split()
    if len(parts) == 3:
        try:
            target_id = int(parts[1])
            amount = float(parts[2])
        except ValueError:
            bot.send_message(message.chat.id, "ব্যবহার: `/deduct <user_id> <amount>`", parse_mode="Markdown")
            return
    elif len(parts) == 2 and message.reply_to_message:
        target_id = extract_user_id_from_message(message.reply_to_message)
        if not target_id:
            bot.send_message(message.chat.id, "❌ Reply করা মেসেজ থেকে User ID পাওয়া যায়নি।")
            return
        try:
            amount = float(parts[1])
        except ValueError:
            bot.send_message(message.chat.id, "❌ সঠিক amount দিন।")
            return
    else:
        bot.send_message(message.chat.id, "ব্যবহার: `/deduct <user_id> <amount>` অথবা কোনো মেসেজে reply করে `/deduct <amount>`", parse_mode="Markdown")
        return
    credit_wallet(target_id, -amount)
    bot.send_message(message.chat.id, f"✅ `{target_id}` → **৳{amount:.0f}** কাটা হয়েছে।\n💰 নতুন ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}", parse_mode="Markdown")
    try:
        bot.send_message(target_id, f"📉 আপনার ওয়ালেট থেকে **৳{amount:.0f}** কাটা হয়েছে।\n💼 বর্তমান ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}", parse_mode="Markdown")
    except Exception:
        pass


@bot.message_handler(commands=['backup'])
def admin_backup(message):
    if not is_admin(message.chat.id):
        bot.send_message(message.chat.id, "⛔ অনুমতি নেই।")
        return
    db_path = 'hamlet_fashion.db'
    if not os.path.exists(db_path):
        bot.send_message(message.chat.id, "❌ ডেটাবেজ ফাইল পাওয়া যায়নি।")
        return
    with open(db_path, 'rb') as f:
        bot.send_document(
            message.chat.id,
            f,
            caption=f"📦 **hamlet_fashion.db** ব্যাকআপ",
            parse_mode="Markdown"
        )


# ─── Main Menu Buttons ───────────────────────────────────────────────────────
@bot.message_handler(func=lambda m: m.text == "🛍️ Shop")
def shop(message):
    order_data.pop(message.chat.id, None)
    send_product_menu(message.chat.id)


@bot.message_handler(func=lambda m: m.text == "💰 Wallet")
def wallet(message):
    chat_id = message.chat.id
    balance = get_wallet_balance(chat_id)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💸 Withdraw Request", callback_data="withdraw_request"))
    bot.send_message(
        chat_id,
        f"💰 **আপনার ওয়ালেট**\n━━━━━━━━━━━━━━\n"
        f"💵 ব্যালেন্স: **৳{balance:.2f}**\n━━━━━━━━━━━━━━",
        reply_markup=markup, parse_mode="Markdown"
    )


@bot.message_handler(func=lambda m: m.text == "📦 My Orders")
def my_orders(message):
    chat_id = message.chat.id
    orders = get_user_orders(chat_id)
    returns = get_user_returns(chat_id)

    if not orders:
        bot.send_message(chat_id, "📦 আপনার কোনো অর্ডার নেই।")
        return

    text = "📦 **আপনার অর্ডার হিস্ট্রি**\n━━━━━━━━━━━━━━\n"
    for o in orders[:10]:
        text += f"{STATUS_EMOJI.get(o[14], '')} **#{o[0]}** — {o[2]} ({o[4]}) × {o[6]} পিস — ৳{o[9]} — {o[14]}\n"

    if returns:
        text += "\n↩️ **রিটার্ন হিস্ট্রি**\n"
        for r in returns:
            text += f"  ↩️ #{r[0]} — {r[2]} — ৳{r[9]}\n"

    bot.send_message(chat_id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda m: m.text == "🚚 Track")
def track_prompt(message):
    msg = bot.send_message(message.chat.id, "🔍 আপনার **Order ID** টাইপ করুন (যেমন: 12):", parse_mode="Markdown")
    bot.register_next_step_handler(msg, do_track)


def do_track(message):
    try:
        order_id = int(message.text.strip())
        o = get_order(order_id)
        if not o or o[1] != message.chat.id:
            bot.send_message(message.chat.id, "❌ এই Order ID টি পাওয়া যায়নি।")
        else:
            bot.send_message(
                message.chat.id,
                f"📦 **অর্ডার #{o[0]} স্ট্যাটাস**\n"
                f"━━━━━━━━━━━━━━\n"
                f"🛍 {o[2]} | 🎨 {o[3]} | 📐 {o[4]}\n"
                f"🔢 {o[6]} পিস | 💰 ৳{o[9]}\n"
                f"━━━━━━━━━━━━━━\n"
                f"{STATUS_EMOJI.get(o[14], '')} **স্ট্যাটাস: {o[14]}**\n"
                f"🕐 অর্ডার তারিখ: {o[15][:10]}",
                parse_mode="Markdown"
            )
    except ValueError:
        bot.send_message(message.chat.id, "❌ সঠিক Order ID দিন।")
    send_main_menu(message.chat.id)


@bot.message_handler(func=lambda m: m.text == "📞 Support")
def support(message):
    bot.send_message(
        message.chat.id,
        "📞 **সাপোর্টের জন্য যোগাযোগ করুন:**\nTelegram: @himelian\\_hamlet",
        parse_mode="Markdown"
    )


@bot.message_handler(func=lambda m: m.text == "📂 Product Catalog")
def product_catalog(message):
    chat_id = message.chat.id
    products = get_all_products()
    if not products:
        bot.send_message(chat_id, "📂 এখনো কোনো প্রোডাক্ট যোগ করা হয়নি।\nঅ্যাডমিন শীঘ্রই ক্যাটালগ আপডেট করবে।")
        return
    bot.send_message(chat_id, f"📂 **প্রোডাক্ট ক্যাটালগ** ({len(products)} টি প্রোডাক্ট)", parse_mode="Markdown")
    for p in products:
        # p: 0:id, 1:name, 2:category, 3:base_price, 4:image_file_id, 5:is_active, 6:created_at
        caption = (
            f"🏷 **{p[1]}**\n"
            f"📁 ক্যাটাগরি: {p[2]}\n"
            f"💵 বেজ মূল্য: ৳{p[3]:.0f}\n"
            f"_(আপনি এর উপরে নিজের মার্জিন যোগ করতে পারবেন)_"
        )
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(
            f"🛒 অর্ডার করুন — {p[1]}",
            callback_data=f"catalog_{p[0]}"
        ))
        try:
            if p[4]:
                bot.send_photo(chat_id, p[4], caption=caption, parse_mode="Markdown", reply_markup=markup)
            else:
                bot.send_message(chat_id, caption, parse_mode="Markdown", reply_markup=markup)
        except Exception as e:
            print(f"Catalog send failed: {e}")


@bot.message_handler(func=lambda m: m.text == "📊 Sales Report")
def sales_report(message):
    chat_id = message.chat.id
    total_orders, total_delivered, total_profit = get_user_stats(chat_id)
    pending   = total_orders - total_delivered
    balance   = get_wallet_balance(chat_id)
    bot.send_message(
        chat_id,
        f"📊 **আপনার সেলস রিপোর্ট**\n"
        f"━━━━━━━━━━━━━━\n"
        f"📦 মোট অর্ডার      : {total_orders} টি\n"
        f"✅ ডেলিভার হয়েছে  : {total_delivered} টি\n"
        f"🕐 চলমান অর্ডার   : {pending} টি\n"
        f"━━━━━━━━━━━━━━\n"
        f"📈 মোট প্রফিট অর্জিত: **৳{total_profit:.2f}**\n"
        f"💰 বর্তমান ওয়ালেট  : **৳{balance:.2f}**\n"
        f"━━━━━━━━━━━━━━",
        parse_mode="Markdown"
    )


# ─── Order Flow ──────────────────────────────────────────────────────────────
def send_product_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("👕 T-Shirt (৳৫০০ থেকে)", callback_data="product_T-Shirt"),
        types.InlineKeyboardButton("🧥 Hoodie (৳৯০০ থেকে)", callback_data="product_Hoodie"),
        types.InlineKeyboardButton("👔 Oversized Tee (৳৭০০ থেকে)", callback_data="product_Oversized-Tee"),
    )
    bot.send_message(chat_id, "🛍️ প্রোডাক্ট বেছে নিন:", reply_markup=markup)


def send_color_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    for color in COLORS:
        markup.add(types.InlineKeyboardButton(color, callback_data=f"color_{color}"))
    bot.send_message(chat_id, "🎨 রঙ বেছে নিন:", reply_markup=markup)


def send_size_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=3)
    size_labels = {
        'S': 'S (+৳0)', 'M': 'M (+৳0)', 'L': 'L (+৳0)',
        'XL': 'XL (+৳50)', 'XXL': 'XXL (+৳100)'
    }
    for s, label in size_labels.items():
        markup.add(types.InlineKeyboardButton(label, callback_data=f"size_{s}"))
    bot.send_message(chat_id, "📐 সাইজ বেছে নিন:", reply_markup=markup)


def send_print_size_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📌 Pocket Size (+৳0)", callback_data="psize_Pocket Size"),
        types.InlineKeyboardButton("📄 A4 (+৳50)", callback_data="psize_A4"),
        types.InlineKeyboardButton("🗞 A3 (+৳100)", callback_data="psize_A3"),
    )
    bot.send_message(chat_id, "🖨 প্রিন্ট সাইজ বেছে নিন:", reply_markup=markup)


def send_delivery_zone_menu(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🏙 Inside Dhaka (+৳80)", callback_data="zone_Inside Dhaka"),
        types.InlineKeyboardButton("🌍 Outside Dhaka (+৳150)", callback_data="zone_Outside Dhaka"),
    )
    bot.send_message(chat_id, "📦 ডেলিভারি জোন বেছে নিন:", reply_markup=markup)


# ─── Admin Step Helpers ──────────────────────────────────────────────────────
def _save_new_price(message, product_id, product_name):
    chat_id = message.chat.id
    if not is_admin(chat_id):
        return
    try:
        new_price = float(message.text.strip())
        update_product_price(product_id, new_price)
        bot.send_message(
            chat_id,
            f"✅ **{product_name}** এর বেজ মূল্য আপডেট হয়েছে: ৳{new_price:.0f}",
            parse_mode="Markdown"
        )
    except ValueError:
        msg = bot.send_message(chat_id, "❌ সংখ্যায় লিখুন (যেমন: 600)")
        bot.register_next_step_handler(msg, lambda m: _save_new_price(m, product_id, product_name))


def _admin_wallet_step(message):
    chat_id = message.chat.id
    if not is_admin(chat_id):
        return
    if message.text and message.text.strip().lower() == '/cancel':
        bot.send_message(chat_id, "❌ বাতিল হয়েছে।")
        return
    try:
        parts = message.text.strip().split()
        target_id = int(parts[0])
        amount = float(parts[1])
        adjust_wallet(target_id, amount, "Admin adjust")
        sign = "যোগ" if amount >= 0 else "কাটা"
        bot.send_message(
            chat_id,
            f"✅ `{target_id}` → **৳{abs(amount):.0f}** {sign} হয়েছে।\n"
            f"💰 নতুন ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}",
            parse_mode="Markdown"
        )
        try:
            if amount >= 0:
                bot.send_message(target_id, f"💰 আপনার ওয়ালেটে **৳{amount:.0f}** যোগ হয়েছে!\n💼 বর্তমান ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}", parse_mode="Markdown")
            else:
                bot.send_message(target_id, f"📉 আপনার ওয়ালেট থেকে **৳{abs(amount):.0f}** কাটা হয়েছে।\n💼 বর্তমান ব্যালেন্স: ৳{get_wallet_balance(target_id):.2f}", parse_mode="Markdown")
        except Exception:
            pass
    except (ValueError, IndexError):
        msg = bot.send_message(chat_id, "❌ ফরম্যাট: `<user_id> <amount>` — আবার চেষ্টা করুন:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, _admin_wallet_step)


def _do_broadcast(message):
    chat_id = message.chat.id
    if not is_admin(chat_id):
        return
    if message.text and message.text.strip().lower() == '/cancel':
        bot.send_message(chat_id, "❌ Broadcast বাতিল হয়েছে।")
        return
    users = get_all_users()
    sent, failed = 0, 0
    for u in users:
        uid = u[0]
        if str(uid) == str(ADMIN_CHAT_ID):
            continue
        try:
            if message.photo:
                bot.send_photo(uid, message.photo[-1].file_id,
                               caption=message.caption or "", parse_mode="Markdown")
            elif message.text:
                bot.send_message(uid, message.text, parse_mode="Markdown")
            else:
                bot.copy_message(uid, chat_id, message.message_id)
            sent += 1
        except Exception:
            failed += 1
    bot.send_message(
        chat_id,
        f"📢 **Broadcast সম্পন্ন!**\n✅ পাঠানো হয়েছে: {sent} জনকে\n❌ ব্যর্থ: {failed}",
        parse_mode="Markdown"
    )


# ─── Callback Query Router ───────────────────────────────────────────────────
@bot.callback_query_handler(func=lambda call: True)
def callback_router(call):
    chat_id = call.message.chat.id
    data = call.data
    bot.answer_callback_query(call.id)

    # ══════════════════════ SUPER ADMIN CALLBACKS ══════════════════════════════
    if data.startswith("adm_"):
        if not is_admin(chat_id):
            bot.send_message(chat_id, "⛔ অনুমতি নেই।")
            return

        # ── Home ──────────────────────────────────────────────────────────────
        if data == "adm_home":
            send_admin_home(chat_id)
            return

        # ── Stats ─────────────────────────────────────────────────────────────
        if data == "adm_stats":
            u, to, dl, rev, tp, pp = get_platform_stats()
            bot.send_message(
                chat_id,
                f"📊 **প্ল্যাটফর্ম স্ট্যাটিস্টিক্স**\n"
                f"━━━━━━━━━━━━━━━\n"
                f"👥 মোট ইউজার   : {u}\n"
                f"📦 মোট অর্ডার  : {to}\n"
                f"✅ ডেলিভার্ড  : {dl}\n"
                f"🛍 একটিভ প্রোডাক্ট: {pp}\n"
                f"━━━━━━━━━━━━━━━\n"
                f"💰 মোট রেভেনিউ  : ৳{rev:.0f}\n"
                f"📈 মোট প্রফিট   : ৳{tp:.0f}",
                parse_mode="Markdown"
            )
            return

        # ── Active Orders ─────────────────────────────────────────────────────
        if data == "adm_orders":
            orders = get_active_orders()
            if not orders:
                bot.send_message(chat_id, "✅ কোনো পেন্ডিং অর্ডার নেই।")
                return
            for o in orders:
                text = (
                    f"📦 **অর্ডার #{o[0]}** — {STATUS_EMOJI.get(o[14], '')} {o[14]}\n"
                    f"👤 User ID: `{o[1]}`\n"
                    f"🛍 {o[2]} | 🎨 {o[3]} | 📐 {o[4]}\n"
                    f"🖨 {o[5]} | 🔢 {o[6]} পিস\n"
                    f"📍 {o[11]}\n"
                    f"💰 ৳{o[9]} | 💳 {o[12]}\n"
                    f"🕐 {o[15][:10]}"
                )
                markup = types.InlineKeyboardMarkup(row_width=2)
                for s in STATUSES:
                    if s != o[14]:
                        markup.add(types.InlineKeyboardButton(
                            f"{STATUS_EMOJI.get(s, '')} → {s}",
                            callback_data=f"upd_{o[0]}_{s}"
                        ))
                try:
                    if o[10]:
                        bot.send_photo(chat_id, o[10], caption=text,
                                       parse_mode="Markdown", reply_markup=markup)
                    else:
                        bot.send_message(chat_id, text, parse_mode="Markdown", reply_markup=markup)
                except Exception as e:
                    print(f"Order send failed: {e}")
            return

        # ── Product List ──────────────────────────────────────────────────────
        if data == "adm_products":
            products = get_all_products()
            if not products:
                bot.send_message(chat_id, "📭 কোনো প্রোডাক্ট নেই।")
                return
            for p in products:
                # p: id, name, category, base_price, image_file_id, is_active
                text = (
                    f"🏷 **{p[1]}** (#{p[0]})\n"
                    f"📁 ক্যাটাগরি: {p[2]}\n"
                    f"💵 বেজ মূল্য: ৳{p[3]:.0f}"
                )
                markup = types.InlineKeyboardMarkup(row_width=2)
                markup.add(
                    types.InlineKeyboardButton("✏️ Edit Price", callback_data=f"adm_editprice_{p[0]}"),
                    types.InlineKeyboardButton("🗑 Delete", callback_data=f"adm_delprod_{p[0]}"),
                )
                try:
                    if p[4]:
                        bot.send_photo(chat_id, p[4], caption=text,
                                       parse_mode="Markdown", reply_markup=markup)
                    else:
                        bot.send_message(chat_id, text, parse_mode="Markdown", reply_markup=markup)
                except Exception as e:
                    print(f"Product send failed: {e}")
            return

        # ── Edit Product Price ────────────────────────────────────────────────
        if data.startswith("adm_editprice_"):
            product_id = int(data[len("adm_editprice_"):])
            p = get_product(product_id)
            if not p:
                bot.send_message(chat_id, "❌ প্রোডাক্ট পাওয়া যায়নি।")
                return
            msg = bot.send_message(
                chat_id,
                f"✏️ **{p[1]}** এর নতুন বেজ মূল্য লিখুন (সংখ্যায়):",
                parse_mode="Markdown"
            )
            bot.register_next_step_handler(msg, lambda m: _save_new_price(m, product_id, p[1]))
            return

        # ── Delete Product ────────────────────────────────────────────────────
        if data.startswith("adm_delprod_"):
            product_id = int(data[len("adm_delprod_"):])
            p = get_product(product_id)
            if not p:
                bot.send_message(chat_id, "❌ প্রোডাক্ট পাওয়া যায়নি।")
                return
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("✅ হ্যাঁ, মুছুন", callback_data=f"adm_confirmdel_{product_id}"),
                types.InlineKeyboardButton("❌ বাতিল", callback_data="adm_products"),
            )
            bot.send_message(
                chat_id,
                f"⚠️ **{p[1]}** ক্যাটালগ থেকে মুছবেন?",
                parse_mode="Markdown",
                reply_markup=markup
            )
            return

        if data.startswith("adm_confirmdel_"):
            product_id = int(data[len("adm_confirmdel_"):])
            p = get_product(product_id)
            if p:
                deactivate_product(product_id)
                bot.send_message(chat_id, f"🗑 **{p[1]}** ক্যাটালগ থেকে সরানো হয়েছে।", parse_mode="Markdown")
            return

        # ── Add Product ───────────────────────────────────────────────────────
        if data == "adm_addproduct":
            admin_add_product_data[chat_id] = {}
            msg = bot.send_message(chat_id, "📝 নতুন প্রোডাক্টের **নাম** লিখুন:", parse_mode="Markdown")
            bot.register_next_step_handler(msg, ap_get_name)
            return

        # ── Wallet Adjust ─────────────────────────────────────────────────────
        if data == "adm_wallet":
            msg = bot.send_message(
                chat_id,
                "💰 **Wallet Adjust**\nফরম্যাট: `<user_id> <amount>`\n"
                "নেগেটিভ amount দিলে কাটা হবে।\nউদাহরণ: `123456789 500` বা `123456789 -200`",
                parse_mode="Markdown"
            )
            bot.register_next_step_handler(msg, _admin_wallet_step)
            return

        # ── Broadcast ─────────────────────────────────────────────────────────
        if data == "adm_broadcast":
            msg = bot.send_message(
                chat_id,
                "📢 **Broadcast**\nযে মেসেজটি পাঠাতে চান সেটি লিখুন (টেক্সট বা ছবি সহ ক্যাপশন):\n"
                "বাতিল করতে /cancel লিখুন।",
                parse_mode="Markdown"
            )
            bot.register_next_step_handler(msg, _do_broadcast)
            return

        return
    # ══════════════════════ END ADMIN CALLBACKS ════════════════════════════════

    # ── Admin: status update ──────────────────────────────────────────────────
    if data.startswith("upd_"):
        parts = data.split("_", 2)
        order_id = int(parts[1])
        new_status = parts[2]
        order_before = get_order(order_id)   # snapshot BEFORE update
        old_status = order_before[14] if order_before else None
        update_order_status(order_id, new_status)
        order = get_order(order_id)

        # Rebuild fresh buttons — all statuses except the current one
        new_markup = types.InlineKeyboardMarkup(row_width=2)
        for s in STATUSES:
            if s != new_status:
                new_markup.add(types.InlineKeyboardButton(
                    f"{STATUS_EMOJI.get(s, '')} → {s}",
                    callback_data=f"upd_{order_id}_{s}"
                ))

        # Rebuild clean order caption from DB
        if order:
            updated_caption = (
                f"📦 **অর্ডার #{order[0]}** — {STATUS_EMOJI.get(new_status, '')} **{new_status}**\n"
                f"👤 User ID: `{order[1]}`\n"
                f"🛍 {order[2]} | 🎨 {order[3]} | 📐 {order[4]}\n"
                f"🖨 {order[5]} | 🔢 {order[6]} পিস\n"
                f"📍 {order[11]}\n"
                f"💰 ৳{order[9]} | 💳 {order[12]}\n"
                f"🕐 {order[15][:10]}"
            )
        else:
            updated_caption = call.message.caption or call.message.text or ""

        try:
            if call.message.photo:
                bot.edit_message_caption(
                    caption=updated_caption,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    parse_mode="Markdown",
                    reply_markup=new_markup
                )
            else:
                bot.edit_message_text(
                    text=updated_caption,
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    parse_mode="Markdown",
                    reply_markup=new_markup
                )
        except Exception as e:
            print(f"Edit message failed: {e}")

        if order:
            # order indices: 0:id,1:chat_id,...,14:status,15:created_at,16:sale_price,17:profit
            vendor_chat_id = order[1]
            profit = order[17] if len(order) > 17 else 0

            if new_status == 'Delivered' and profit and profit > 0:
                # Credit profit on delivery
                credit_wallet(vendor_chat_id, profit)
                try:
                    bot.send_message(
                        vendor_chat_id,
                        f"🎉 **অর্ডার #{order_id} ডেলিভার হয়েছে!**\n"
                        f"📈 আপনার প্রফিট **৳{profit:.0f}** ওয়ালেটে যোগ হয়েছে।\n"
                        f"💰 বর্তমান ব্যালেন্স: ৳{get_wallet_balance(vendor_chat_id):.2f}",
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass

            elif new_status == 'Returned' and old_status == 'Delivered' and profit and profit > 0:
                # Deduct profit only if it was previously credited (order was Delivered before)
                credit_wallet(vendor_chat_id, -profit)
                try:
                    bot.send_message(
                        vendor_chat_id,
                        f"↩️ **অর্ডার #{order_id} রিটার্ন হয়েছে।**\n"
                        f"📉 পূর্বে যোগ হওয়া প্রফিট **৳{profit:.0f}** ওয়ালেট থেকে কাটা হয়েছে।\n"
                        f"💰 বর্তমান ব্যালেন্স: ৳{get_wallet_balance(vendor_chat_id):.2f}",
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass

            else:
                # Generic status update notification
                try:
                    bot.send_message(
                        vendor_chat_id,
                        f"{STATUS_EMOJI.get(new_status, '')} **আপনার অর্ডার #{order_id} স্ট্যাটাস আপডেট হয়েছে:**\n"
                        f"নতুন স্ট্যাটাস: **{new_status}**",
                        parse_mode="Markdown"
                    )
                except Exception:
                    pass
        return

    # ── Catalog: start order from catalog product ─────────────────────────────
    if data.startswith("catalog_"):
        product_id = int(data[len("catalog_"):])
        p = get_product(product_id)
        if not p:
            bot.send_message(chat_id, "❌ প্রোডাক্টটি পাওয়া যায়নি।")
            return
        order_data[chat_id] = {
            'product': p[1],
            'catalog_base_price': p[3],
            'step': 'color'
        }
        bot.send_message(
            chat_id,
            f"🛒 **{p[1]}** অর্ডার শুরু হচ্ছে...\n💵 বেজ মূল্য: ৳{p[3]:.0f}",
            parse_mode="Markdown"
        )
        send_color_menu(chat_id)
        return

    # ── Wallet: withdrawal request ────────────────────────────────────────────
    if data == "withdraw_request":
        balance = get_wallet_balance(chat_id)
        if balance <= 0:
            bot.send_message(chat_id, "❌ আপনার ওয়ালেটে পর্যাপ্ত ব্যালেন্স নেই।")
            return
        msg = bot.send_message(chat_id, f"💸 উইথড্র করতে চান কত টাকা? (সর্বোচ্চ ৳{balance:.0f})\nআপনার বিকাশ নম্বর সহ লিখুন। উদাহরণ:\n`500 01XXXXXXXXX`", parse_mode="Markdown")
        bot.register_next_step_handler(msg, process_withdrawal, balance)
        return

    # ── Order flow ────────────────────────────────────────────────────────────
    if data.startswith("product_"):
        product = data[len("product_"):]
        order_data[chat_id] = {'product': product, 'step': 'color'}
        send_color_menu(chat_id)

    elif data.startswith("color_"):
        color = data[len("color_"):]
        if chat_id not in order_data:
            send_main_menu(chat_id)
            return
        order_data[chat_id]['color'] = color
        order_data[chat_id]['step'] = 'size'
        send_size_menu(chat_id)

    elif data.startswith("size_"):
        size = data[len("size_"):]
        if chat_id not in order_data:
            send_main_menu(chat_id)
            return
        order_data[chat_id]['size'] = size
        order_data[chat_id]['step'] = 'design'
        bot.send_message(chat_id, "🎨 এখন আপনার ডিজাইনটি (PNG/JPG) পাঠান।")

    elif data.startswith("psize_"):
        print_size = data[len("psize_"):]
        if chat_id not in order_data:
            send_main_menu(chat_id)
            return
        order_data[chat_id]['print_size'] = print_size
        order_data[chat_id]['step'] = 'quantity'
        msg = bot.send_message(chat_id, "🔢 কতটি পিস লাগবে? (সংখ্যায় লিখুন)")
        bot.register_next_step_handler(msg, process_quantity)

    elif data.startswith("zone_"):
        zone = data[len("zone_"):]
        if chat_id not in order_data:
            send_main_menu(chat_id)
            return
        order_data[chat_id]['delivery_zone'] = zone
        d = order_data[chat_id]
        unit = calc_unit_price(d['product'], d['size'], d['print_size'], d.get('catalog_base_price'))
        delivery = DELIVERY_CHARGES[zone]
        total = unit * d['quantity'] + delivery
        order_data[chat_id]['unit_price'] = unit
        order_data[chat_id]['delivery_charge'] = delivery
        order_data[chat_id]['total_price'] = total
        summary = order_summary_text(d, unit, delivery, total)
        msg = bot.send_message(
            chat_id,
            summary + (
                f"\n\n🏷 **আপনার কাস্টমারের কাছ থেকে কত টাকা নেবেন?**\n"
                f"_(আপনার সেল প্রাইস লিখুন — বেজ মূল্য ৳{total:.0f})_"
            ),
            parse_mode="Markdown"
        )
        bot.register_next_step_handler(msg, process_sale_price)


# ─── Next-step Handlers ───────────────────────────────────────────────────────
def process_sale_price(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        send_main_menu(chat_id)
        return
    try:
        sale_price = float(message.text.strip())
        base_total = order_data[chat_id]['total_price']
        if sale_price < base_total:
            msg = bot.send_message(
                chat_id,
                f"⚠️ সেল প্রাইস বেজ মূল্যের (৳{base_total:.0f}) চেয়ে কম হতে পারবে না।\nআবার লিখুন:",
                parse_mode="Markdown"
            )
            bot.register_next_step_handler(msg, process_sale_price)
            return
        profit = sale_price - base_total
        order_data[chat_id]['sale_price'] = sale_price
        order_data[chat_id]['profit'] = profit
        msg = bot.send_message(
            chat_id,
            f"✅ সেল প্রাইস: ৳{sale_price:.0f}\n"
            f"📈 আপনার প্রফিট হবে: **৳{profit:.0f}** (ডেলিভারির পর ওয়ালেটে যোগ হবে)\n\n"
            f"📍 এবার আপনার **ডেলিভারি ঠিকানা ও ফোন নম্বর** দিন:",
            parse_mode="Markdown"
        )
        bot.register_next_step_handler(msg, process_contact)
    except ValueError:
        msg = bot.send_message(chat_id, "❌ সংখ্যায় লিখুন (যেমন: 900)")
        bot.register_next_step_handler(msg, process_sale_price)


def process_withdrawal(message, balance):
    chat_id = message.chat.id
    try:
        parts = message.text.strip().split()
        amount = float(parts[0])
        bkash = parts[1] if len(parts) > 1 else "N/A"
        if amount > balance:
            bot.send_message(chat_id, "❌ ব্যালেন্স অপর্যাপ্ত।")
            return
        credit_wallet(chat_id, -amount)
        create_withdrawal(chat_id, amount, bkash)
        bot.send_message(chat_id, f"✅ উইথড্র রিকোয়েস্ট পাঠানো হয়েছে।\nপরিমাণ: ৳{amount:.0f}\nবিকাশ: {bkash}\n\nআমাদের টিম শীঘ্রই পাঠিয়ে দেবে। 😊")
        try:
            bot.send_message(ADMIN_CHAT_ID, f"💸 **উইথড্র রিকোয়েস্ট**\nUser: `{chat_id}`\nপরিমাণ: ৳{amount:.0f}\nবিকাশ: {bkash}", parse_mode="Markdown")
        except Exception:
            pass
    except Exception:
        bot.send_message(chat_id, "❌ সঠিকভাবে লিখুন। উদাহরণ: `500 01XXXXXXXXX`", parse_mode="Markdown")
    send_main_menu(chat_id)


@bot.message_handler(content_types=['photo'])
def handle_design(message):
    chat_id = message.chat.id
    d = order_data.get(chat_id)
    if not d or d.get('step') != 'design':
        if not is_admin(chat_id):
            bot.send_message(chat_id, "আগে 🛍️ Shop থেকে প্রোডাক্ট সিলেক্ট করুন।")
        return
    order_data[chat_id]['design_file_id'] = message.photo[-1].file_id
    order_data[chat_id]['step'] = 'print_size'
    send_print_size_menu(chat_id)


def process_quantity(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        send_main_menu(chat_id)
        return
    try:
        qty = int(message.text.strip())
        if qty < 1:
            raise ValueError
        order_data[chat_id]['quantity'] = qty
        order_data[chat_id]['step'] = 'delivery'
        send_delivery_zone_menu(chat_id)
    except ValueError:
        msg = bot.send_message(chat_id, "❌ সঠিক সংখ্যা দিন (যেমন: 2)")
        bot.register_next_step_handler(msg, process_quantity)


def process_contact(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        send_main_menu(chat_id)
        return
    order_data[chat_id]['contact_info'] = message.text
    d = order_data[chat_id]
    bkash_msg = bot.send_message(
        chat_id,
        f"💰 মোট পরিশোধযোগ্য: **৳{d['total_price']:.0f}**\n\n"
        f"বিকাশে পাঠান: `01XXXXXXXXX`\n"
        f"পাঠানোর পর আপনার **বিকাশ ট্রানজেকশন আইডি** পাঠান।",
        parse_mode="Markdown"
    )
    bot.register_next_step_handler(bkash_msg, process_trx)


def process_trx(message):
    chat_id = message.chat.id
    if chat_id not in order_data:
        send_main_menu(chat_id)
        return
    d = order_data[chat_id]
    d['trx_id'] = message.text
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID:{chat_id}"

    order_id = create_order(
        chat_id=chat_id,
        product=d['product'],
        color=d['color'],
        size=d['size'],
        print_size=d['print_size'],
        quantity=d['quantity'],
        unit_price=d['unit_price'],
        delivery_charge=d['delivery_charge'],
        total_price=d['total_price'],
        design_file_id=d.get('design_file_id'),
        contact_info=d['contact_info'],
        trx_id=d['trx_id'],
        delivery_zone=d['delivery_zone'],
        sale_price=d.get('sale_price', 0),
        profit=d.get('profit', 0)
    )

    bot.send_message(
        chat_id,
        f"✅ **পেমেন্ট ডিটেইলস পেয়েছি!**\n"
        f"আপনার অর্ডার কনফার্ম হয়েছে।\n\n"
        f"📦 **Order ID: #{order_id}**\n"
        f"এই ID দিয়ে আপনি অর্ডার ট্র্যাক করতে পারবেন।\n\n"
        f"আমাদের টিম শীঘ্রই আপনাকে কল করবে। 😊",
        parse_mode="Markdown"
    )

    order_data.pop(chat_id, None)
    notify_admin(d, order_id, username, d['unit_price'], d['delivery_charge'], d['total_price'])
    send_main_menu(chat_id, "নতুন কিছু করতে নিচের মেনু ব্যবহার করুন:")


# ─── Fallback ─────────────────────────────────────────────────────────────────
@bot.message_handler(func=lambda message: True)
def fallback(message):
    send_main_menu(message.chat.id)


print("Bot is running...")
bot.infinity_polling()
