# Telegram Clothing Brand Bot

A Telegram bot for a clothing brand that lets customers browse products, select items, and submit design files for order processing.

## Features
- Product selection menu (T-Shirt, Hoodie, Oversized Tee)
- Design file upload handling (photo or document)
- Confirmation message on design receipt

## Setup
- **Runtime**: Python
- **Library**: pyTelegramBotAPI
- **Entry point**: `bot.py`

## Environment Variables
- `TELEGRAM_BOT_TOKEN` — Telegram Bot API token from BotFather (stored as a secret)

## Architecture
- Single file bot (`bot.py`)
- Uses `telebot.polling()` for long-polling message updates
- Workflow: `Start application` runs `python bot.py`
