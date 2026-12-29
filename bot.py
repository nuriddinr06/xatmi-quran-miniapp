import logging
import os
import random
from datetime import datetime, timedelta, timezone
import requests
from telegram import ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.error import TelegramError
from telegram.ext import (
    Application, CallbackQueryHandler, ChatMemberHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("xatmi-bot")

OWNER_ID = 6195052653
GROUP_ID = int(os.environ.get("GROUP_CHAT_ID", "-1005939404425"))
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://nuriddinr06.github.io/xatmi-quran-miniapp/")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://aquvhfjejdczckbubjag.supabase.co")
TZ_PLUS_5 = timezone(timedelta(hours=5))

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
SUPABASE_ANON_KEY = os.environ["SUPABASE_ANON_KEY"].strip()
TEACHER_PIN = os.environ.get("TEACHER_PIN", "").strip() or str(random.randint(100000, 999999))

DEFAULT_INTRO = (
    "Assalomu alaykum! Men Qishki Xatmi Qur’on tizimining rasmiy yordamchi botiman.\n"
    "Muddat: 28.12.2026 – 26.01.2027 (30 kunlik siklik rotatsiya).\n"
    "Har bir talaba Mini App ichida o‘z Telegram hisobini bir marta biriktiradi va "
    "kunlik juzini 1 tugma bilan belgilaydi."
)
PENDING_INTRO = {"text": DEFAULT_INTRO, "awaiting_edit": False}


def approval_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Ha, yuborish va pin qilish", callback_data="intro_approve")],
        [
            InlineKeyboardButton("Matnni tahrirlash", callback_data="intro_edit"),
            InlineKeyboardButton("Bekor qilish", callback_data="intro_cancel"),
        ],
    ])


async def send_owner_approval(bot) -> None:
    await bot.send_message(
        chat_id=OWNER_ID,
        text=f"Guruhga ({GROUP_ID}) yuborish uchun tanishtiruv matni tasdig‘i:\n\n{PENDING_INTRO['text']}",
        reply_markup=approval_kb(),
    )


async def post_startup(app: Application) -> None:
    await app.bot.send_message(chat_id=OWNER_ID, text=f"Ustoz/Egasi PIN-kodi: {TEACHER_PIN}")
    await send_owner_approval(app.bot)


async def on_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cm: ChatMemberUpdated | None = update.my_chat_member
    if cm and cm.chat.id == GROUP_ID and cm.new_chat_member.status in ("member", "administrator"):
        await send_owner_approval(context.bot)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Mini App’ni ochish", web_app=WebAppInfo(url=WEBAPP_URL))]])
    await update.message.reply_text("Qishki Xatmi Qur’on Mini App:", reply_markup=kb)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id == OWNER_ID and PENDING_INTRO["awaiting_edit"]:
        PENDING_INTRO["text"] = update.message.text.strip()
        PENDING_INTRO["awaiting_edit"] = False
        await send_owner_approval(context.bot)


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if q.from_user.id != OWNER_ID:
        await q.answer("Bu amal faqat Egasi (6195052653) uchun.", show_alert=True)
        return

    if q.data == "intro_cancel":
        await q.answer("Bekor qilindi.")
        await q.edit_message_text("Guruhga yuborish bekor qilindi.")
    elif q.data == "intro_edit":
        PENDING_INTRO["awaiting_edit"] = True
        await q.answer()
        await context.bot.send_message(chat_id=OWNER_ID, text="Yangi tanishtiruv matnini shu yerga yuboring.")
    elif q.data == "intro_approve":
        await q.answer("Yuborilmoqda...")
        msg = await context.bot.send_message(
            chat_id=GROUP_ID,
            text=PENDING_INTRO["text"],
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Mini App", web_app=WebAppInfo(url=WEBAPP_URL))]]),
        )
        try:
            await context.bot.pin_chat_message(chat_id=GROUP_ID, message_id=msg.message_id, disable_notification=True)
            await q.edit_message_text("Guruhga yuborildi va pin qilindi.")
        except TelegramError as exc:
            await q.edit_message_text(f"Yuborildi, lekin pin qilib bo‘lmadi (can_pin_messages): {exc}")


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).post_init(post_startup).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
