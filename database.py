import sqlite3
from datetime import datetime

DB_PATH = 'hamlet_fashion.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        chat_id        INTEGER PRIMARY KEY,
        username       TEXT,
        wallet_balance REAL DEFAULT 0,
        created_at     TEXT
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
        sale_price      REAL DEFAULT 0,
        profit          REAL DEFAULT 0,
        FOREIGN KEY (chat_id) REFERENCES users(chat_id)
    )''')

    # Migrate existing DB: add columns if they don't exist yet
    for col, definition in [('sale_price', 'REAL DEFAULT 0'), ('profit', 'REAL DEFAULT 0')]:
        try:
            c.execute(f'ALTER TABLE orders ADD COLUMN {col} {definition}')
        except Exception:
            pass

    c.execute('''CREATE TABLE IF NOT EXISTS withdrawal_requests (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id      INTEGER,
        amount       REAL,
        bkash_number TEXT,
        status       TEXT DEFAULT 'Pending',
        created_at   TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS wallet_adjustments (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id    INTEGER,
        amount     REAL,
        reason     TEXT,
        admin_id   INTEGER,
        created_at TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        name          TEXT NOT NULL,
        category      TEXT,
        base_price    REAL NOT NULL,
        image_file_id TEXT,
        is_active     INTEGER DEFAULT 1,
        created_at    TEXT
    )''')

    conn.commit()
    conn.close()


# ─── Product Catalog ──────────────────────────────────────────────────────────
def add_product(name, category, base_price, image_file_id=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        'INSERT INTO products (name, category, base_price, image_file_id, is_active, created_at) VALUES (?, ?, ?, ?, 1, ?)',
        (name, category, base_price, image_file_id, datetime.now().isoformat())
    )
    product_id = c.lastrowid
    conn.commit()
    conn.close()
    return product_id


def get_all_products():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM products WHERE is_active = 1 ORDER BY category, name')
    products = c.fetchall()
    conn.close()
    return products


def get_product(product_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM products WHERE id = ?', (product_id,))
    product = c.fetchone()
    conn.close()
    return product


def deactivate_product(product_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE products SET is_active = 0 WHERE id = ?', (product_id,))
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


def adjust_wallet(chat_id, amount, admin_id, reason="Manual adjustment"):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE users SET wallet_balance = wallet_balance + ? WHERE chat_id = ?', (amount, chat_id))
    c.execute(
        'INSERT INTO wallet_adjustments (chat_id, amount, reason, admin_id, created_at) VALUES (?, ?, ?, ?, ?)',
        (chat_id, amount, reason, admin_id, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
    # Return new balance
    conn2 = sqlite3.connect(DB_PATH)
    c2 = conn2.cursor()
    c2.execute('SELECT wallet_balance FROM users WHERE chat_id = ?', (chat_id,))
    row = c2.fetchone()
    conn2.close()
    return row[0] if row else 0.0


def create_order(chat_id, product, color, size, print_size, quantity,
                 unit_price, delivery_charge, total_price,
                 design_file_id, contact_info, trx_id, delivery_zone,
                 sale_price=0, profit=0):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''INSERT INTO orders
        (chat_id, product, color, size, print_size, quantity,
         unit_price, delivery_charge, total_price,
         design_file_id, contact_info, trx_id, delivery_zone,
         status, created_at, sale_price, profit)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?)''',
        (chat_id, product, color, size, print_size, quantity,
         unit_price, delivery_charge, total_price,
         design_file_id, contact_info, trx_id, delivery_zone,
         datetime.now().isoformat(), sale_price, profit))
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


def get_all_users():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT chat_id, username FROM users')
    users = c.fetchall()
    conn.close()
    return users


def get_platform_stats():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM users')
    total_users = c.fetchone()[0]
    c.execute('SELECT COUNT(*) FROM orders')
    total_orders = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM orders WHERE status='Delivered'")
    delivered = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(total_price),0) FROM orders WHERE status='Delivered'")
    revenue = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(profit),0) FROM orders WHERE status='Delivered'")
    total_profit = c.fetchone()[0]
    c.execute('SELECT COUNT(*) FROM products WHERE is_active=1')
    total_products = c.fetchone()[0]
    conn.close()
    return total_users, total_orders, delivered, revenue, total_profit, total_products


def update_product_price(product_id, new_price):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('UPDATE products SET base_price = ? WHERE id = ?', (new_price, product_id))
    conn.commit()
    conn.close()


def get_user_stats(chat_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM orders WHERE chat_id = ?", (chat_id,))
    total_orders = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM orders WHERE chat_id = ? AND status = 'Delivered'", (chat_id,))
    total_delivered = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(profit), 0) FROM orders WHERE chat_id = ? AND status = 'Delivered'", (chat_id,))
    total_profit = c.fetchone()[0]
    conn.close()
    return total_orders, total_delivered, total_profit


def create_withdrawal(chat_id, amount, bkash_number):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        'INSERT INTO withdrawal_requests (chat_id, amount, bkash_number, status, created_at) VALUES (?, ?, ?, "Pending", ?)',
        (chat_id, amount, bkash_number, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
