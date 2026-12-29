import io
import os
import random
from datetime import datetime, timedelta, timezone
import requests
from PIL import Image, ImageDraw
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
GROUP_CHAT_ID = int(os.environ.get("GROUP_CHAT_ID", "-1005939404425"))
CREATOR_ID = int(os.environ["CREATOR_ID"])
TEACHER_ID = 6195052653
ADMIN_IDS = {CREATOR_ID, TEACHER_ID}

WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://nuriddinr06.github.io/xatmi-quran-miniapp/")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://aquvhfjejdczckbubjag.supabase.co")
SUPABASE_ANON_KEY = os.environ["SUPABASE_ANON_KEY"].strip()

TZ_PLUS_5 = timezone(timedelta(hours=5))
TEACHER_PIN = os.environ.get("TEACHER_PIN") or str(random.randint(100000, 999999))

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


def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Hisobot", callback_data="adm_report"),
            InlineKeyboardButton("Ogohlantirish", callback_data="adm_warn"),
        ],
        [
            InlineKeyboardButton("Rasm", callback_data="adm_img"),
            InlineKeyboardButton("Hisobot fayli", callback_data="adm_doc"),
        ],
        [InlineKeyboardButton("Mini App", web_app=WebAppInfo(url=WEBAPP_URL))],
    ])


def fetch_done_set(date_str: str) -> set[str]:
    resp = requests.get(
        f"{SUPABASE_URL}/rest/v1/logs",
        params={"log_date": f"eq.{date_str}", "select": "user_name,status"},
        headers={"apikey": SUPABASE_ANON_KEY, "Authorization": f"Bearer {SUPABASE_ANON_KEY}"},
        timeout=20,
    )
    resp.raise_for_status()
    return {r["user_name"] for r in resp.json() if r.get("status") == "done"}


async def post_startup(app: Application) -> None:
    msg = await app.bot.send_message(
        chat_id=GROUP_CHAT_ID,
        text=(
            "Qishki Xatmi Qur’on Bot\n"
            "28.12.2026 – 26.01.2027 • 30 kunlik rotatsiya.\n"
            "Quyidagi tugmalar faqat mas’ullar (yaratuvchi va ustoz) uchun ishlaydi."
        ),
        reply_markup=admin_keyboard(),
    )
    try:
        await app.bot.pin_chat_message(
            chat_id=GROUP_CHAT_ID,
            message_id=msg.message_id,
            disable_notification=True,
        )
    except Exception:
        pass

    for uid in ADMIN_IDS:
        try:
            await app.bot.send_message(
                chat_id=uid,
                text=f"Ustoz PIN-kodi (maxfiy): {TEACHER_PIN}",
            )
        except Exception:
            pass


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Qishki Xatmi Mini App:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Ochish", web_app=WebAppInfo(url=WEBAPP_URL))]
        ]),
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    uid = q.from_user.id
    if uid not in ADMIN_IDS:
        await q.answer("Bu amal faqat yaratuvchi va ustoz (6195052653) uchun.", show_alert=True)
        return

    today = datetime.now(TZ_PLUS_5).strftime("%Y-%m-%d")
    done_set = fetch_done_set(today)
    missing = [n for n in ROSTER if n not in done_set]

    if q.data == "adm_report":
        await q.answer()
        await q.message.reply_text(f"Hisobot ({today}): {len(done_set)}/{len(ROSTER)} bajarildi.")
    elif q.data == "adm_warn":
        await q.answer("Ogohlantirish yuborildi.")
        await q.message.reply_text(
            f"Eslatma ({today}): bugungi juzni belgilashni unutmang. Qolganlar: {len(missing)} nafar."
        )
    elif q.data == "adm_img":
        await q.answer("Rasm tayyorlanmoqda...")
        img = Image.new("RGB", (720, 240), (13, 19, 28))
        draw = ImageDraw.Draw(img)
        draw.text((32, 65), f"Qishki Xatmi — {today}", fill=(214, 182, 109))
        draw.text((32, 120), f"Bajarildi: {len(done_set)} / {len(ROSTER)}", fill=(238, 242, 246))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        await q.message.reply_photo(photo=buf, caption=f"Hisobot rasmi — {today}")
    elif q.data == "adm_doc":
        await q.answer("Fayl tayyorlanmoqda...")
        lines = [f"Qishki Xatmi — {today} ({len(done_set)}/{len(ROSTER)})"]
        for i, name in enumerate(ROSTER, 1):
            mark = "OK" if name in done_set else "--"
            lines.append(f"{i}. [{mark}] {name}")
        buf = io.BytesIO("\n".join(lines).encode("utf-8"))
        buf.name = f"qishki-xatmi-{today}.txt"
        await q.message.reply_document(document=buf, caption=f"Hisobot fayli — {today}")


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).post_init(post_startup).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.run_polling()


if __name__ == "__main__":
    main()
