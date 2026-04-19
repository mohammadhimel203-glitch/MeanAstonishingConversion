import sqlite3
from datetime import datetime

DB_PATH = 'hamlet_fashion.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        chat_id     INTEGER PRIMARY KEY,
        username    TEXT,
        wallet_balance REAL DEFAULT 0,
        created_at  TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id         INTEGER,
        product         TEXT,
        color           TEXT,
        size            TEXT,
        print_size      TEXT,
        quantity        INTEGER,
        unit_price      REAL,
        delivery_charge REAL,
        total_price     REAL,
        design_file_id  TEXT,
        contact_info    TEXT,
        trx_id          TEXT,
        delivery_zone   TEXT,
        status          TEXT DEFAULT 'Pending',
        created_at      TEXT,
        FOREIGN KEY (chat_id) REFERENCES users(chat_id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS withdrawal_requests (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id     INTEGER,
        amount      REAL,
        bkash_number TEXT,
        status      TEXT DEFAULT 'Pending',
        created_at  TEXT
    )''')

    conn.commit()
    conn.close()


def get_or_create_user(chat_id, username):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE chat_id = ?', (chat_id,))
    user = c.fetchone()
    if not user:
        c.execute(
            'INSERT INTO users (chat_id, username, wallet_balance, created_at) VALUES (?, ?, 0, ?)',
            (chat_id, username or 'Unknown', datetime.now().isoformat())
        )
        conn.commit()
        c.execute('SELECT * FROM users WHERE chat_id = ?', (chat_id,))
        user = c.fetchone()
    conn.close()
    return user


def get_wallet_balance(chat_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT wallet_balance FROM users WHERE chat_id = ?', (chat_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0.0


def credit_wallet(chat_id, amount):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE users SET wallet_balance = wallet_balance + ? WHERE chat_id = ?', (amount, chat_id))
    conn.commit()
    conn.close()


def create_order(chat_id, product, color, size, print_size, quantity,
                 unit_price, delivery_charge, total_price,
                 design_file_id, contact_info, trx_id, delivery_zone):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''INSERT INTO orders
        (chat_id, product, color, size, print_size, quantity,
         unit_price, delivery_charge, total_price,
         design_file_id, contact_info, trx_id, delivery_zone, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)''',
        (chat_id, product, color, size, print_size, quantity,
         unit_price, delivery_charge, total_price,
         design_file_id, contact_info, trx_id, delivery_zone,
         datetime.now().isoformat()))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id


def get_order(order_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
    order = c.fetchone()
    conn.close()
    return order


def get_user_orders(chat_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM orders WHERE chat_id = ? ORDER BY created_at DESC', (chat_id,))
    orders = c.fetchall()
    conn.close()
    return orders


def get_user_returns(chat_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE chat_id = ? AND status = 'Returned' ORDER BY created_at DESC", (chat_id,))
    orders = c.fetchall()
    conn.close()
    return orders


def get_active_orders():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE status NOT IN ('Delivered', 'Returned') ORDER BY created_at DESC")
    orders = c.fetchall()
    conn.close()
    return orders


def update_order_status(order_id, status):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))
    conn.commit()
    conn.close()


def create_withdrawal(chat_id, amount, bkash_number):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        'INSERT INTO withdrawal_requests (chat_id, amount, bkash_number, status, created_at) VALUES (?, ?, ?, "Pending", ?)',
        (chat_id, amount, bkash_number, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
