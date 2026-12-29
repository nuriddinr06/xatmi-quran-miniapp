import datetime
import json
import os
from zoneinfo import ZoneInfo
import requests

TZ = ZoneInfo("Asia/Tashkent")
CHAT_ID = -1005939404425
TEACHER_ID = 6195052653
START_ISO = "2026-12-28"

DEFAULT_SUPABASE_URL = "https://aquvhfjejdczckbubjag.supabase.co"
MINIAPP_LINK = "https://t.me/Xatmdambot?startapp=1"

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

REPLY_MARKUP = json.dumps({
    "inline_keyboard": [
        [{"text": "Qishki Xatmi — Kirish", "url": MINIAPP_LINK}]
    ]
})


def env_first(*names: str, default: str = "") -> str:
    for name in names:
        val = (os.environ.get(name) or "").strip()
        if val:
            return val
    return default


def now_tashkent() -> datetime.datetime:
    return datetime.datetime.now(TZ)


def day_index(report_date: str) -> int:
    start = datetime.date.fromisoformat(START_ISO)
    current = datetime.date.fromisoformat(report_date)
    return max(0, min(29, (current - start).days))


def juz_for(idx: int, report_date: str) -> int:
    return ((idx + day_index(report_date)) % 30) + 1


def sb_headers(key: str) -> dict:
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def get_saved_message_id(sb_url: str, key: str, chat_id: int, report_date: str) -> int | None:
    url = (
        f"{sb_url}/rest/v1/group_report_messages"
        f"?chat_id=eq.{chat_id}&report_date=eq.{report_date}&select=message_id&limit=1"
    )
    r = requests.get(url, headers=sb_headers(key), timeout=20)
    r.raise_for_status()
    rows = r.json()
    if rows and rows[0].get("message_id") is not None:
        return int(rows[0]["message_id"])
    return None


def save_message_id(sb_url: str, key: str, chat_id: int, report_date: str, message_id: int, pinned: bool) -> None:
    url = f"{sb_url}/rest/v1/rpc/upsert_group_report_message"
    payload = {
        "p_chat_id": chat_id,
        "p_report_date": report_date,
        "p_message_id": message_id,
        "p_pinned": pinned,
    }
    r = requests.post(url, headers=sb_headers(key), json=payload, timeout=20)
    if r.status_code >= 400:
        # Agar RPC nomi boshqacha bo'lsa, jadvalga to'g'ridan-to'g'ri upsert
        fallback_url = f"{sb_url}/rest/v1/group_report_messages?on_conflict=chat_id,report_date"
        fb_headers = sb_headers(key)
        fb_headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
        fb = requests.post(
            fallback_url,
            headers=fb_headers,
            json={
                "chat_id": chat_id,
                "report_date": report_date,
                "message_id": message_id,
                "pinned": pinned,
            },
            timeout=20,
        )
        fb.raise_for_status()


def get_done_indices(sb_url: str, key: str, report_date: str) -> set[int]:
    done: set[int] = set()
    for table in ("juz_logs", "daily_logs", "report_logs"):
        url = f"{sb_url}/rest/v1/{table}?log_date=eq.{report_date}&select=user_idx,status"
        r = requests.get(url, headers=sb_headers(key), timeout=15)
        if r.status_code == 200:
            for row in r.json():
                status = str(row.get("status") or "").lower()
                if status in ("done", "read", "completed", "ok", "true", "1"):
                    if row.get("user_idx") is not None:
                        done.add(int(row["user_idx"]))
            break
    return done


def build_report_text(report_date: str, done_indices: set[int], is_final: bool) -> str:
    done_lines = []
    unread_lines = []
    for idx, name in enumerate(ROSTER):
        juz = juz_for(idx, report_date)
        if idx in done_indices:
            done_lines.append(f"{idx + 1}. {name} — {juz}-pora")
        else:
            unread_lines.append(f"{idx + 1}. {name} — {juz}-pora")

    header = "YAKUNIY HISOBOT" if is_final else "KUNLIK XATMI HISOBOTI"
    lines = [
        f"{header} ({report_date})",
        f"O‘qiganlar: {len(done_lines)}/{len(ROSTER)}",
        "",
        "O‘qiganlar:",
        *(done_lines or ["— Hali yo‘q"]),
        "",
        "O‘qimaganlar:",
        *(unread_lines or ["— Barchasi o‘qilgan"]),
    ]
    return "\n".join(lines)


def tg_pin(bot_token: str, chat_id: int, message_id: int) -> None:
    requests.post(
        f"https://api.telegram.org/bot{bot_token}/pinChatMessage",
        json={"chat_id": chat_id, "message_id": message_id, "disable_notification": True},
        timeout=20,
    )


def tg_send_or_edit(bot_token: str, chat_id: int, text: str, message_id: int | None = None) -> tuple[int, bool]:
    base = f"https://api.telegram.org/bot{bot_token}"
    if message_id:
        r = requests.post(
            f"{base}/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text,
                "reply_markup": REPLY_MARKUP,
            },
            timeout=20,
        )
        data = r.json()
        if data.get("ok"):
            return message_id, False
        desc = (data.get("description") or "").lower()
        if "message is not modified" in desc:
            return message_id, False

    r = requests.post(
        f"{base}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": text,
            "reply_markup": REPLY_MARKUP,
        },
        timeout=20,
    )
    r.raise_for_status()
    new_id = int(r.json()["result"]["message_id"])
    return new_id, True


def tg_send_direct(bot_token: str, chat_id: int, text: str) -> None:
    requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json={"chat_id": chat_id, "text": text},
        timeout=20,
    )


def main() -> None:
    bot_token = env_first("BOT_TOKEN", "TELEGRAM_BOT_TOKEN")
    sb_url = env_first("SUPABASE_URL", default=DEFAULT_SUPABASE_URL).rstrip("/")
    sb_key = env_first("SUPABASE_SERVICE_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY")

    if not bot_token:
        raise RuntimeError("BOT_TOKEN topilmadi")
    if not sb_key:
        raise RuntimeError("SUPABASE_SERVICE_KEY yoki SUPABASE_ANON_KEY topilmadi")

    now = now_tashkent()
    report_date = now.strftime("%Y-%m-%d")
    is_final = (now.hour == 23 and now.minute >= 50) or (
        env_first("REPORT_MODE").lower() == "final"
    )

    done_indices = get_done_indices(sb_url, sb_key, report_date)
    text = build_report_text(report_date, done_indices, is_final=is_final)

    existing_id = get_saved_message_id(sb_url, sb_key, CHAT_ID, report_date)
    msg_id, created_new = tg_send_or_edit(bot_token, CHAT_ID, text, existing_id)

    if created_new:
        tg_pin(bot_token, CHAT_ID, msg_id)
        save_message_id(sb_url, sb_key, CHAT_ID, report_date, msg_id, pinned=True)

    if is_final:
        tg_send_direct(bot_token, TEACHER_ID, text)


if __name__ == "__main__":
    main()
