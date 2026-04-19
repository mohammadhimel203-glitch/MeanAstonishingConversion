# Aozora Fashion — Telegram Order Bot

A Telegram bot for Aozora Fashion that handles the full customer order flow: product selection, design upload, address collection, and payment instructions.

## Features
- Inline keyboard product menu (T-Shirt, Hoodie, Oversized Tee) with prices
- Design image upload and local saving per customer
- Step-by-step address and phone number collection
- Order summary with bKash payment instructions
- Session-based order state tracking per user

## Order Flow
1. Customer sends `/start`
2. Picks a product via inline button
3. Uploads their design image (PNG/JPG)
4. Provides delivery address and phone number
5. Receives order summary with payment details

## Setup
- **Runtime**: Python
- **Library**: pyTelegramBotAPI
- **Entry point**: `bot.py`

## Environment Variables
- `TELEGRAM_BOT_TOKEN` — Telegram Bot API token from BotFather (stored as a secret)

## Architecture
- Single file bot (`bot.py`)
- In-memory `order_data` dict holds session state per `chat_id`
- Design images saved as `design_<chat_id>.jpg` in the project root
- Uses `bot.infinity_polling()` for reliable long-polling
- Workflow: `Start application` runs `python bot.py`
