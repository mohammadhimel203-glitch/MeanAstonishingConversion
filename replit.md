# Hamlet Fashion — Full POD Telegram Bot

A complete Print-on-Demand platform built on Telegram, similar to Qikink. Handles the full order lifecycle from product selection to delivery, with a full Super Admin Panel accessible entirely from Telegram.

## Features

### Customer Side
- **Main Menu**: 🛍️ Shop | 📂 Product Catalog | 💰 Wallet | 📦 My Orders | 🚚 Track | 📊 Sales Report | 📞 Support
- **Order Flow**: Product → Color → Size → Design Upload → Print Size → Quantity → Delivery Zone → Sale Price → Contact → bKash Payment → Confirmation
- **Dynamic Pricing**: Base price + size surcharge + print size surcharge + delivery charge
- **Order Tracking**: Track live status using Order ID
- **Wallet**: View balance, request withdrawal with bKash number
- **Order History**: View all orders + return history
- **Sales Report**: Total orders, delivered count, total profit earned
- **Product Catalog**: Browse all products with images and base prices; one-tap ordering

### Super Admin Panel (`/admin`)
- Home menu with 6 sections via inline buttons
- **➕ Add Product** — 4-step guided flow: name → category → price → photo
- **📂 Product List** — View all products with ✏️ Edit Price and 🗑 Delete buttons per product
- **📝 Active Orders** — All open orders with design photos and [Set Shipped] [Set Delivered] [Set Returned] buttons
- **💰 Wallet Adjust** — Enter `<user_id> <amount>` to credit or deduct (negative for deduct)
- **📢 Broadcast** — Send any text/photo to ALL registered users instantly
- **📊 Stats** — Total users, orders, delivered count, active products, revenue, profit

### Admin Commands
| Command | Usage |
|---------|-------|
| `/admin` | Open Super Admin Panel |
| `/pay <user_id> <amount>` | Add to user wallet (also works as reply) |
| `/deduct <user_id> <amount>` | Deduct from user wallet (also works as reply) |
| `/backup` | Receive SQLite database file in chat |
| `/addproduct` | Start add-product flow via command |
| `/removeproduct <id>` | Remove product from catalog |
| `/credit <chat_id> <amount>` | Credit wallet |
| `/adjust <user_id> <amount> [reason]` | Adjust wallet with optional reason |
| `/myid` | Get your numeric Telegram chat ID |

### Profit & Wallet System
- Vendor sets their own selling price per order; profit = sale_price - total_price
- Profit auto-credited to wallet on Delivered
- Profit auto-deducted from wallet on Returned (only if previously Delivered)

## Pricing Logic
| Item | S/M/L | XL | XXL |
|------|-------|----|-----|
| T-Shirt | ৳500 | ৳550 | ৳600 |
| Hoodie | ৳900 | ৳950 | ৳1000 |
| Oversized Tee | ৳700 | ৳750 | ৳800 |

Print Size: Pocket +৳0, A4 +৳50, A3 +৳100
Delivery: Inside Dhaka ৳80, Outside Dhaka ৳150

## Order Status Flow
Pending → Processing → Shipped → Delivered → Returned

## Files
- `bot.py` — Main bot logic and all handlers
- `database.py` — SQLite helper functions
- `hamlet_fashion.db` — SQLite database (auto-created)

## Environment Variables
- `TELEGRAM_BOT_TOKEN` — Bot token from BotFather
- `ADMIN_CHAT_ID` — Admin's numeric Telegram chat ID (use `/myid` to find it)
