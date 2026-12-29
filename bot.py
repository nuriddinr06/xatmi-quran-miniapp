import json
import logging
import os
from datetime import datetime, timedelta, timezone
import requests
from telegram import KeyboardButton, ReplyKeyboardMarkup, Update, WebAppInfo
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("simple-xatmi-bot")

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
GROUP_ID = int(os.environ.get("GROUP_CHAT_ID", "-1005939404425"))
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://nuriddinr06.github.io/xatmi-quran-miniapp/")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://aquvhfjejdczckbubjag.supabase.co").strip()
SUPABASE_ANON_KEY = os.environ["SUPABASE_ANON_KEY"].strip()
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", SUPABASE_ANON_KEY).strip()
START_DATE = datetime(2026, 12, 28, tzinfo=timezone(timedelta(hours=5)))

ROSTER = [
    "Sodiqov Dostonbek", "Abduvosiyev Adhamjon", "Asqarov Muhammadyusuf", "Ismoilov Abduraxim",
    "Mamatoyirov Ibrohimjon", "Maxmudov Muxriddin", "Muhammadov Komronbek", "Muxtorov Adhamjon",
    "Mo‘ydinov Muhammadqodir", "Normurodov Abubakr", "Nurullayev Abdulbosit", "Raxmonaliyev Nuriddin",
    "Siddiqov Abdulatif", "Yusupjonov Abdug‘ofur", "Xusanov Shavkatbek", "Abdusalomov Abduvahob",
    "Abdug‘aniyev Xabibullo", "Aminboyev Abdullatif", "Axmadjonov Abdullox", "Kamoliddinov Ismoiljon",
    "Maxammadkarimov Muxammadiy", "Maxammatjonov Shukurullo", "Maxmudjonov Abdullajon", "Nosirov Omadullo",
    "Qahhorov Lazizjon", "Ro‘ziboyev Fazliddin", "Salimov Xondamir", "Usmanov Muxammadrizo",
    "Yusupov Abdulhamid", "Sodiqov Dostonbek",
]

GROUP_MSG_ID: dict[str, int] = {}


def sb_headers(service: bool = False) -> dict:
    key = SUPABASE_SERVICE_KEY if service else SUPABASE_ANON_KEY
    return {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def fetch_done(date_str: str) -> set[int]:
    r = requests.get(
        f"{SUPABASE_URL}/rest/v1/logs",
        params={"log_date": f"eq.{date_str}", "status": "eq.done", "select": "user_idx"},
        headers=sb_headers(False),
        timeout=15,
    )
    r.raise_for_status()
    return {int(x["user_idx"]) for x in r.json() if x.get("user_idx") is not None}


def build_text(date_str: str, day_idx: int, done: set[int]) -> str:
    done_lines = [f"{i+1}. {n} ({((i+day_idx)%30)+1}-juz)" for i, n in enumerate(ROSTER) if i in done]
    left_lines = [f"{i+1}. {n} ({((i+day_idx)%30)+1}-juz)" for i, n in enumerate(ROSTER) if i not in done]
    return (
        f"Qishki Xatmi — {date_str} ({len(done_lines)}/30)\n\n"
        f"O‘qiganlar:\n" + ("\n".join(done_lines) if done_lines else "—") + "\n\n"
        f"O‘qimaganlar:\n" + ("\n".join(left_lines) if left_lines else "Barchasi o‘qidi.")
    )


async def edit_group_message(bot, date_str: str, day_idx: int) -> None:
    done = fetch_done(date_str)
    text = build_text(date_str, day_idx, done)
    msg_id = GROUP_MSG_ID.get(date_str)
    if not msg_id:
        r = requests.get(
            f"{SUPABASE_URL}/rest/v1/group_report_messages",
            params={"chat_id": f"eq.{GROUP_ID}", "report_date": f"eq.{date_str}", "select": "message_id"},
            headers=sb_headers(False),
            timeout=15,
        )
        rows = r.json() if r.ok else []
        if rows:
            msg_id = int(rows[0]["message_id"])
            GROUP_MSG_ID[date_str] = msg_id

    if msg_id:
        try:
            await bot.edit_message_text(chat_id=GROUP_ID, message_id=msg_id, text=text)
            return
        except TelegramError as e:
            logger.warning("editMessageText xatosi: %s", e)

    sent = await bot.send_message(chat_id=GROUP_ID, text=text)
    GROUP_MSG_ID[date_str] = sent.message_id
    requests.post(
        f"{SUPABASE_URL}/rest/v1/rpc/upsert_group_report_message",
        headers=sb_headers(True),
        json={"p_chat_id": GROUP_ID, "p_report_date": date_str, "p_message_id": sent.message_id, "p_pinned": False},
        timeout=15,
    )


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    kb = ReplyKeyboardMarkup(
        [[KeyboardButton("Qishki Xatmi", web_app=WebAppInfo(url=WEBAPP_URL))]],
        resize_keyboard=True,
    )
    await update.message.reply_text("Kirish uchun tugmani bosing:", reply_markup=kb)


async def on_webapp_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    raw = update.effective_message.web_app_data.data
    data = json.loads(raw)
    date_str = data.get("date") or datetime.now(timezone(timedelta(hours=5))).strftime("%Y-%m-%d")
    now_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    day_idx = max(0, min(29, (now_date - START_DATE.date()).days))
    await edit_group_message(context.bot, date_str, day_idx)


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, on_webapp_data))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
