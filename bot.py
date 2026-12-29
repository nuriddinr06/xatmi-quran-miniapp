import asyncio
import io
import logging
import os
import random
from datetime import datetime, timedelta, timezone
import requests
from PIL import Image, ImageDraw
from telegram import ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("xatmi-bot")

TEACHER_ID = 6195052653
GROUP_ID = int(os.environ.get("GROUP_CHAT_ID", "-1005939404425"))
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://nuriddinr06.github.io/xatmi-quran-miniapp/")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://aquvhfjejdczckbubjag.supabase.co")
TZ_PLUS_5 = timezone(timedelta(hours=5))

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


def require_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise RuntimeError(f"Missing required env var: {name}")
    return val


BOT_TOKEN = require_env("BOT_TOKEN")
SUPABASE_ANON_KEY = require_env("SUPABASE_ANON_KEY")
CREATOR_ID = int(os.environ.get("CREATOR_ID", str(TEACHER_ID)))
ADMIN_IDS = {CREATOR_ID, TEACHER_ID}
TEACHER_PIN = os.environ.get("TEACHER_PIN", "").strip() or str(random.randint(100000, 999999))


def intro_text() -> str:
    return (
        "Assalomu alaykum! Men Qishki Xatmi Qur’on tizimining yordamchi botiman.\n"
        "Muddat: 28.12.2026 – 26.01.2027 (30 kunlik rotatsiya).\n"
        "Har bir talaba Mini App ichida o‘z Telegram hisobiga biriktirilgan o‘rindan "
        "kunlik juzini belgilaydi. Yakuniy hisobot har kuni 23:59 (Toshkent) da guruhga "
        "yuboriladi va qadab qo‘yiladi."
    )


def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("DM Hisobot", callback_data="adm_report"),
            InlineKeyboardButton("PIN yuborish", callback_data="adm_pin"),
        ],
        [
            InlineKeyboardButton("Rasm (DM)", callback_data="adm_img"),
            InlineKeyboardButton("Fayl (DM)", callback_data="adm_doc"),
        ],
        [InlineKeyboardButton("Mini App", web_app=WebAppInfo(url=WEBAPP_URL))],
    ])


def fetch_done_indices(date_str: str) -> set[int]:
    resp = requests.get(
        f"{SUPABASE_URL}/rest/v1/logs",
        params={"log_date": f"eq.{date_str}", "status": "eq.done", "select": "user_idx"},
        headers={"apikey": SUPABASE_ANON_KEY, "Authorization": f"Bearer {SUPABASE_ANON_KEY}"},
        timeout=20,
    )
    resp.raise_for_status()
    return {int(r["user_idx"]) for r in resp.json() if r.get("user_idx") is not None}


async def send_with_pin_fallback(bot, chat_id: int, text: str, reply_markup=None) -> None:
    msg = await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
    try:
        await bot.pin_chat_message(chat_id=chat_id, message_id=msg.message_id, disable_notification=True)
        logger.info("Pinned message %s in chat %s", msg.message_id, chat_id)
    except TelegramError as exc:
        logger.warning("Pin failed in %s: %s", chat_id, exc)
        await bot.send_message(
            chat_id=TEACHER_ID,
            text=f"Diqqat: {chat_id} guruhida xabarni pin qilib bo‘lmadi (can_pin_messages huquqini tekshiring). Xato: {exc}",
        )


async def post_startup(app: Application) -> None:
    await send_with_pin_fallback(app.bot, GROUP_ID, intro_text(), reply_markup=admin_keyboard())
    for admin_id in ADMIN_IDS:
        try:
            await app.bot.send_message(
                chat_id=admin_id,
                text=f"Ustoz/Admin maxfiy PIN-kodi: {TEACHER_PIN}\nBoshqaruv javoblari shu DM ga yuboriladi.",
            )
        except TelegramError as exc:
            logger.warning("DM failed for %s: %s", admin_id, exc)


async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cm: ChatMemberUpdated | None = update.my_chat_member
    if not cm or cm.chat.id != GROUP_ID:
        return
    old_status = cm.old_chat_member.status
    new_status = cm.new_chat_member.status
    if old_status in ("left", "kicked") and new_status in ("member", "administrator"):
        await send_with_pin_fallback(context.bot, GROUP_ID, intro_text(), reply_markup=admin_keyboard())


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Mini App’ni ochish", web_app=WebAppInfo(url=WEBAPP_URL))]])
    await update.message.reply_text(intro_text(), reply_markup=kb)


async def auto_delete_notice(msg) -> None:
    await asyncio.sleep(8)
    try:
        await msg.delete()
    except TelegramError:
        pass


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    if uid not in ADMIN_IDS:
        await q.answer("Bu boshqaruv faqat 6195052653 uchun.", show_alert=True)
        return

    today = datetime.now(TZ_PLUS_5).strftime("%Y-%m-%d")
    done_set = fetch_done_indices(today)
    missing = [f"{i + 1}. {n}" for i, n in enumerate(ROSTER) if i not in done_set]

    if q.data == "adm_pin":
        await context.bot.send_message(chat_id=uid, text=f"Maxfiy PIN-kod ({today}): {TEACHER_PIN}")
        await q.answer("PIN shaxsiy xabarga yuborildi.")
    elif q.data == "adm_report":
        body = (
            f"Hisobot ({today}): {len(done_set)}/{len(ROSTER)} bajarildi.\n"
            f"O‘qimaganlar ({len(missing)}):\n" + ("\n".join(missing) if missing else "Barchasi yakunladi.")
        )
        await context.bot.send_message(chat_id=uid, text=body)
        await q.answer("Hisobot DM ga yuborildi.")
    elif q.data == "adm_img":
        img = Image.new("RGB", (800, 260), (13, 19, 28))
        draw = ImageDraw.Draw(img)
        draw.text((36, 70), f"Qishki Xatmi — {today}", fill=(214, 182, 109))
        draw.text((36, 130), f"Bajarildi: {len(done_set)} / {len(ROSTER)}", fill=(238, 242, 246))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        await context.bot.send_photo(chat_id=uid, photo=buf, caption=f"Hisobot rasmi — {today}")
        await q.answer("Rasm DM ga yuborildi.")
    elif q.data == "adm_doc":
        lines = [f"Qishki Xatmi — {today} ({len(done_set)}/{len(ROSTER)})"]
        for i, n in enumerate(ROSTER, 1):
            lines.append(f"{i}. [{'OK' if (i - 1) in done_set else '--'}] {n}")
        buf = io.BytesIO("\n".join(lines).encode("utf-8"))
        buf.name = f"qishki-xatmi-{today}.txt"
        await context.bot.send_document(chat_id=uid, document=buf, caption=f"Hisobot fayli — {today}")
        await q.answer("Fayl DM ga yuborildi.")

    if q.message and q.message.chat.id == GROUP_ID:
        ack = await context.bot.send_message(chat_id=GROUP_ID, text="Boshqaruv javobi mas’ulning shaxsiy xabariga yuborildi.")
        asyncio.create_task(auto_delete_notice(ack))


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).post_init(post_startup).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
