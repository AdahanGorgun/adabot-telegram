import asyncio
import json
import logging
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from google import genai
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from telegram.request import HTTPXRequest

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

STATE_FILE = Path(__file__).parent / "state.json"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GITHUB_REPO = os.getenv("GITHUB_REPO", "AdahanGorgun/adabot-telegram")
GITHUB_CHECK_INTERVAL_MINUTES = float(os.getenv("GITHUB_CHECK_INTERVAL_MINUTES", "10"))

gemini_client: genai.Client | None = None


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state), encoding="utf-8")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    state = load_state()
    state["chat_id"] = update.effective_chat.id
    save_state(state)
    await update.message.reply_text(
        "Merhaba! Bot çalışıyor. /help ile komutları görebilirsin.\n"
        f"Artık {GITHUB_REPO} reposundaki yeni commit'leri sana haber vereceğim."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Komutlar:\n/start - Botu başlat ve GitHub bildirimlerini aç\n/help - Yardım\n"
        "Diğer mesajlarına Gemini ile cevap veririm."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text
    try:
        interaction = await asyncio.to_thread(
            gemini_client.interactions.create,
            model=GEMINI_MODEL,
            input=user_text,
        )
        reply = interaction.output_text
    except Exception:
        logger.exception("Gemini isteği başarısız oldu")
        reply = "Üzgünüm, şu anda cevap veremiyorum. Az sonra tekrar dene."
    await update.message.reply_text(reply)


async def check_github_updates(context: ContextTypes.DEFAULT_TYPE) -> None:
    state = load_state()
    chat_id = state.get("chat_id")
    if not chat_id:
        return

    url = f"https://api.github.com/repos/{GITHUB_REPO}/commits"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, params={"per_page": 5})
            resp.raise_for_status()
            commits = resp.json()
    except Exception:
        logger.exception("GitHub kontrolü başarısız oldu")
        return

    if not commits:
        return

    latest_sha = commits[0]["sha"]
    last_seen_sha = state.get("last_commit_sha")

    if last_seen_sha is None:
        state["last_commit_sha"] = latest_sha
        save_state(state)
        return

    if latest_sha == last_seen_sha:
        return

    new_commits = []
    for commit in commits:
        if commit["sha"] == last_seen_sha:
            break
        new_commits.append(commit)

    for commit in reversed(new_commits):
        message = commit["commit"]["message"].splitlines()[0]
        commit_url = commit["html_url"]
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"🔔 Yeni commit ({GITHUB_REPO}):\n{message}\n{commit_url}",
        )

    state["last_commit_sha"] = latest_sha
    save_state(state)


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN ortam değişkeni tanımlı değil (.env dosyasına bak).")

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY ortam değişkeni tanımlı değil (.env dosyasına bak).")

    global gemini_client
    gemini_client = genai.Client(api_key=gemini_api_key)

    request = HTTPXRequest(connect_timeout=30.0, read_timeout=30.0, write_timeout=30.0, pool_timeout=30.0)
    application = Application.builder().token(token).request(request).get_updates_request(request).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    application.job_queue.run_repeating(
        check_github_updates,
        interval=GITHUB_CHECK_INTERVAL_MINUTES * 60,
        first=10,
    )

    application.run_polling()


if __name__ == "__main__":
    main()
