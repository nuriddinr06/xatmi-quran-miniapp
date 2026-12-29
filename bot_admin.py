import datetime
import json
import os
import time
from zoneinfo import ZoneInfo
import requests

TZ = ZoneInfo("Asia/Tashkent")
CHAT_ID = -1005939404425
START_ISO = "2026-12-28"
MINIAPP_LINK = "https://t.me/Xatmdambot?startapp=1"
DEFAULT_SUPABASE_URL = "https://aquvhfjejdczckbubjag.supabase.co"

# Asosiy egasi (doim admin huquqiga ega)
OWNER_ID = int(os.environ.get("OWNER_ID", "6195052653"))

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

# Kutilayotgan admin tayinlash holati: {admin_user_id: "add" | "remove"}
PENDING_ADMIN_ACTION: dict[int, str] = {}


def env_first(*names: str, default: str = "") -> str:
    for name in names:
        val = (os.environ.get(name) or "").strip()
        if val:
            return val
    return default


BOT_TOKEN = env_first("BOT_TOKEN", "TELEGRAM_BOT_TOKEN")
SB_URL = env_first("SUPABASE_URL", default=DEFAULT_SUPABASE_URL).rstrip("/")
SB_KEY = env_first("SUPABASE_SERVICE_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN topilmadi")
if not SB_KEY:
    raise RuntimeError("SUPABASE_SERVICE_KEY / SUPABASE_ANON_KEY topilmadi")

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def sb_headers() -> dict:
    return {
        "apikey": SB_KEY,
        "Authorization": f"Bearer {SB_KEY}",
        "Content-Type": "application/json",
    }


def is_admin(user_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    url = f"{SB_URL}/rest/v1/bot_admins?telegram_user_id=eq.{user_id}&select=telegram_user_id&limit=1"
    r = requests.get(url, headers=sb_headers(), timeout=15)
    if r.status_code != 200:
        return False
    return len(r.json()) > 0


def list_admins() -> list[int]:
    url = f"{SB_URL}/rest/v1/bot_admins?select=telegram_user_id&order=created_at.asc"
    r = requests.get(url, headers=sb_headers(), timeout=15)
    ids = {OWNER_ID}
    if r.status_code == 200:
        for row in r.json():
            if row.get("telegram_user_id") is not None:
                ids.add(int(row["telegram_user_id"]))
    return sorted(ids)


def add_admin(target_id: int, actor_id: int) -> bool:
    url = f"{SB_URL}/rest/v1/bot_admins?on_conflict=telegram_user_id"
    headers = sb_headers()
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    r = requests.post(
        url,
        headers=headers,
        json={"telegram_user_id": target_id, "added_by": actor_id},
        timeout=15,
    )
    return r.status_code in (200, 201, 204)


def remove_admin(target_id: int) -> bool:
    if target_id == OWNER_ID:
        return False
    url = f"{SB_URL}/rest/v1/bot_admins?telegram_user_id=eq.{target_id}"
    r = requests.delete(url, headers=sb_headers(), timeout=15)
    return r.status_code in (200, 204)


def today_tashkent() -> str:
    return datetime.datetime.now(TZ).strftime("%Y-%m-%d")


def day_index(report_date: str) -> int:
    start = datetime.date.fromisoformat(START_ISO)
    cur = datetime.date.fromisoformat(report_date)
    return max(0, min(29, (cur - start).days))


def juz_for(idx: int, report_date: str) -> int:
    return ((idx + day_index(report_date)) % 30) + 1


def get_done_indices(report_date: str) -> set[int]:
    done: set[int] = set()
    url = f"{SB_URL}/rest/v1/juz_logs?log_date=eq.{report_date}&select=user_idx,status"
    r = requests.get(url, headers=sb_headers(), timeout=15)
    if r.status_code == 200:
        for row in r.json():
            st = str(row.get("status") or "").lower()
            if st in ("done", "read", "completed", "ok", "true", "1"):
                if row.get("user_idx") is not None:
                    done.add(int(row["user_idx"]))
    return done


def build_report_text(report_date: str, done_indices: set[int], title: str = "KUNLIK XATMI HISOBOTI") -> str:
    done_lines, unread_lines = [], []
    for idx, name in enumerate(ROSTER):
        line = f"{idx + 1}. {name} — {juz_for(idx, report_date)}-pora"
        if idx in done_indices:
            done_lines.append(line)
        else:
            unread_lines.append(line)
    return "\n".join([
        f"{title} ({report_date})",
        f"O‘qiganlar: {len(done_lines)}/{len(ROSTER)}",
        "",
        "O‘qiganlar:",
        *(done_lines or ["— Hali yo‘q"]),
        "",
        "O‘qimaganlar:",
        *(unread_lines or ["— Barchasi o‘qilgan"]),
    ])


def get_saved_message_id(report_date: str) -> int | None:
    url = (
        f"{SB_URL}/rest/v1/group_report_messages"
        f"?chat_id=eq.{CHAT_ID}&report_date=eq.{report_date}&select=message_id&limit=1"
    )
    r = requests.get(url, headers=sb_headers(), timeout=15)
    if r.status_code == 200:
        rows = r.json()
        if rows and rows[0].get("message_id") is not None:
            return int(rows[0]["message_id"])
    return None


def save_message_id(report_date: str, message_id: int, pinned: bool) -> None:
    url = f"{SB_URL}/rest/v1/group_report_messages?on_conflict=chat_id,report_date"
    headers = sb_headers()
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    requests.post(
        url,
        headers=headers,
        json={
            "chat_id": CHAT_ID,
            "report_date": report_date,
            "message_id": message_id,
            "pinned": pinned,
        },
        timeout=15,
    )


def publish_group_report(report_date: str) -> tuple[int, bool]:
    done = get_done_indices(report_date)
    text = build_report_text(report_date, done, "KUNLIK XATMI HISOBOTI")
    markup = json.dumps({
        "inline_keyboard": [[{"text": "Qishki Xatmi — Kirish", "url": MINIAPP_LINK}]]
    })
    existing_id = get_saved_message_id(report_date)
    if existing_id:
        r = requests.post(
            f"{TG_API}/editMessageText",
            json={
                "chat_id": CHAT_ID,
                "message_id": existing_id,
                "text": text,
                "reply_markup": markup,
            },
            timeout=20,
        )
        data = r.json()
        if data.get("ok") or "message is not modified" in (data.get("description") or "").lower():
            return existing_id, False

    r = requests.post(
        f"{TG_API}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text, "reply_markup": markup},
        timeout=20,
    )
    r.raise_for_status()
    msg_id = int(r.json()["result"]["message_id"])
    requests.post(
        f"{TG_API}/pinChatMessage",
        json={"chat_id": CHAT_ID, "message_id": msg_id, "disable_notification": True},
        timeout=20,
    )
    save_message_id(report_date, msg_id, True)
    return msg_id, True


def send_private(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
    payload = {"chat_id": chat_id, "text": text}
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)
    requests.post(f"{TG_API}/sendMessage", json=payload, timeout=20)


def admin_keyboard() -> dict:
    return {
        "keyboard": [
            [{"text": "Admin tayinlash"}, {"text": "Adminni olish"}],
            [{"text": "Adminlar ro‘yxati"}, {"text": "Menga hisobot"}],
            [{"text": "Guruhga qo‘lda e’lon"}],
        ],
        "resize_keyboard": True,
    }


def handle_private_message(msg: dict) -> None:
    user_id = int(msg["from"]["id"])
    chat_id = int(msg["chat"]["id"])
    text = (msg.get("text") or "").strip()

    # Faqat adminlarga menyu va buyruqlar ishlaydi
    if not is_admin(user_id):
        if text.startswith("/start"):
            send_private(chat_id, "Bot faol. Kirish uchun guruhdagi Mini App tugmasidan foydalaning.")
        return

    # Kutilayotgan ID kiritish bosqichi
    if user_id in PENDING_ADMIN_ACTION and not text.startswith("/"):
        action = PENDING_ADMIN_ACTION.pop(user_id)
        # Forward qilingan xabardan ham ID olish mumkin
        target_id = None
        if msg.get("forward_from"):
            target_id = int(msg["forward_from"]["id"])
        elif text.isdigit():
            target_id = int(text)

        if not target_id:
            send_private(chat_id, "Raqamli Telegram ID yuboring (yoki o‘sha odamning xabarini forward qiling).", admin_keyboard())
            return

        if action == "add":
            ok = add_admin(target_id, user_id)
            send_private(
                chat_id,
                f"✅ {target_id} admin qilib tayinlandi (barcha huquqlarga ega)." if ok else "❌ Xatolik yuz berdi.",
                admin_keyboard(),
            )
        elif action == "remove":
            if target_id == OWNER_ID:
                send_private(chat_id, "Asosiy egasini olib bo‘lmaydi.", admin_keyboard())
                return
            ok = remove_admin(target_id)
            send_private(
                chat_id,
                f"🗑 {target_id} adminlikdan olindi." if ok else "❌ Xatolik yuz berdi.",
                admin_keyboard(),
            )
        return

    if text in ("/start", "/admin"):
        send_private(chat_id, "Admin panel (faqat shaxsiy chatda):", admin_keyboard())
    elif text == "Admin tayinlash":
        PENDING_ADMIN_ACTION[user_id] = "add"
        send_private(
            chat_id,
            "Yangi adminning Telegram ID raqamini yuboring (yoki uning xabarini forward qiling):",
            admin_keyboard(),
        )
    elif text == "Adminni olish":
        PENDING_ADMIN_ACTION[user_id] = "remove"
        send_private(
            chat_id,
            "Adminlikdan olinadigan foydalanuvchining Telegram ID raqamini yuboring:",
            admin_keyboard(),
        )
    elif text == "Adminlar ro‘yxati":
        admins = list_admins()
        lines = "\n".join(f"• {aid}" + (" (asosiy)" if aid == OWNER_ID else "") for aid in admins)
        send_private(chat_id, f"Adminlar:\n{lines}", admin_keyboard())
    elif text == "Menga hisobot":
        d = today_tashkent()
        report = build_report_text(d, get_done_indices(d), "ADMIN HISOBOTI")
        send_private(chat_id, report, admin_keyboard())
    elif text == "Guruhga qo‘lda e’lon":
        d = today_tashkent()
        msg_id, created = publish_group_report(d)
        holat = "yangi xabar yuborildi va pinlandi" if created else "mavjud xabar tahrirlandi"
        send_private(chat_id, f"✅ Guruhdagi hisobot ({d}) yangilandi: {holat} (msg_id={msg_id}).", admin_keyboard())


def main() -> None:
    offset = 0
    while True:
        try:
            r = requests.get(
                f"{TG_API}/getUpdates",
                params={"offset": offset, "timeout": 30, "allowed_updates": ["message"]},
                timeout=40,
            )
            data = r.json()
            if data.get("ok"):
                for upd in data.get("result", []):
                    offset = int(upd["update_id"]) + 1
                    msg = upd.get("message")
                    if not msg:
                        continue
                    chat_type = msg.get("chat", {}).get("type")
                    # Guruhdagi xabarlarga umuman javob bermaydi (boshqalarga ko'rinmaydi)
                    if chat_type == "private":
                        handle_private_message(msg)
        except Exception as e:
            print("Polling error:", e)
            time.sleep(3)


if __name__ == "__main__":
    main()
