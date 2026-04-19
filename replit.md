# Hamlet Fashion — Full POD Telegram Bot

A complete Print-on-Demand platform built on Telegram, similar to Qikink. Handles the full order lifecycle from product selection to delivery, with admin controls.

## Features

### Customer Side
- **Main Menu**: 🛍️ Shop | 💰 Wallet | 📦 My Orders | 🚚 Track | 📞 Support
- **Order Flow**: Product → Color → Size → Design Upload → Print Size → Quantity → Delivery Zone → Contact → bKash Payment → Confirmation
- **Dynamic Pricing**: Base price + size surcharge + print size surcharge + delivery charge
- **Order Tracking**: Track live status using Order ID
- **Wallet**: View balance, request withdrawal with bKash number
- **Order History**: View all orders + return history

### Admin Side
- `/admin` — View all active orders with design images and inline status update buttons
- `/credit <chat_id> <amount>` — Manually credit a user's wallet
- Auto-notification on every new order with full details + design photo
- Auto-notification to customer on every status update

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
- `ADMIN_CHAT_ID` — Admin's numeric Telegram chat ID

## Commands
- `/start` — Welcome and main menu
- `/myid` — Get your numeric Telegram chat ID
- `/admin` — Admin panel (admin only)
- `/credit <chat_id> <amount>` — Credit user wallet (admin only)
