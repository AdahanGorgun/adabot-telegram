# adabot-telegram

A Telegram bot built with Python that answers messages using Google's Gemini AI and pings you whenever a new commit lands on this repository.

## What it does

- **AI replies** — any text message you send is forwarded to Gemini, and the model's response is sent back to you in the chat.
- **GitHub activity notifications** — a background job checks this repository every few minutes; when a new commit is pushed, the bot messages you with the commit summary and link.
- **`/start`** — registers your chat so notifications know where to go, and shows a short welcome message.
- **`/help`** — lists available commands.

## How it works

The bot is built on [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot), which handles the Telegram long-polling connection and command/message routing. Incoming text messages are passed to Gemini through the official [`google-genai`](https://ai.google.dev/gemini-api/docs) SDK, and the reply is sent straight back to the user.

For GitHub notifications, the bot's `JobQueue` runs a repeating task that polls the public GitHub REST API (`/repos/{owner}/repo/commits`) for the latest commit SHA. The last seen SHA and the notified chat ID are cached locally in `state.json` (not committed) so the bot only reports genuinely new commits and remembers who to message across restarts.

## Development process

This project started as a simple learning exercise: get a basic Telegram echo bot running end-to-end (BotFather token, polling loop, Git/GitHub setup) and iterated from there —

1. Basic bot skeleton with `/start`, `/help`, and an echo handler.
2. Hardened networking — increased HTTP timeouts and silenced verbose request logging (which was leaking the bot token into the console) after hitting intermittent connection timeouts.
3. Replaced the echo handler with real Gemini-powered responses, and added the GitHub commit watcher/notifier described above.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# fill in .env with your own values, see below
python bot.py
```

### Environment variables (`.env`)

| Variable | Required | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | yes | Token from [@BotFather](https://t.me/BotFather) |
| `GEMINI_API_KEY` | yes | API key from [Google AI Studio](https://ai.google.dev/) |
| `GEMINI_MODEL` | no | Defaults to `gemini-3.5-flash-lite` |
| `GITHUB_REPO` | no | Repo to watch for commits, defaults to `AdahanGorgun/adabot-telegram` |
| `GITHUB_CHECK_INTERVAL_MINUTES` | no | Polling interval, defaults to `10` |

`.env` is git-ignored — never commit real tokens or keys.

## Commands

- `/start` — start the bot and enable GitHub commit notifications for this chat
- `/help` — show available commands
- Any other message — answered by Gemini
