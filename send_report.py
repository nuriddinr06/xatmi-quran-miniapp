import os
import sys
from datetime import datetime, timedelta, timezone
import requests

ROSTER = [
    "Sodiqov Dostonbek",
    "Abduvosiyev Adhamjon",
    "Asqarov Muhammadyusuf",
    "Ismoilov Abduraxim",
    "Mamatoyirov Ibrohimjon",
    "Maxmudov Muxriddin",
    "Muhammadov Komronbek",
    "Muxtorov Adhamjon",
    "Mo‘ydinov Muhammadqodir",
    "Normurodov Abubakr",
    "Nurullayev Abdulbosit",
    "Raxmonaliyev Nuriddin",
    "Siddiqov Abdulatif",
    "Yusupjonov Abdug‘ofur",
    "Xusanov Shavkatbek",
    "Abdusalomov Abduvahob",
    "Abdug‘aniyev Xabibullo",
    "Aminboyev Abdullatif",
    "Axmadjonov Abdullox",
    "Kamoliddinov Ismoiljon",
    "Maxammadkarimov Muxammadiy",
    "Maxammatjonov Shukurullo",
    "Maxmudjonov Abdullajon",
    "Nosirov Omadullo",
    "Qahhorov Lazizjon",
    "Ro‘ziboyev Fazliddin",
    "Salimov Xondamir",
    "Usmanov Muxammadrizo",
    "Yusupov Abdulhamid",
    "Sodiqov Dostonbek",
]

START_DATE = datetime(2026, 12, 28, tzinfo=timezone(timedelta(hours=5)))
GROUP_ID = "-1005939404425"
TEACHER_ID = "6195052653"
SUPABASE_URL = "https://aquvhfjejdczckbubjag.supabase.co"


def require_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        print(f"ERROR: Missing required env var {name}", file=sys.stderr)
        sys.exit(1)
    return val


def main() -> None:
    bot_token = require_env("BOT_TOKEN")
    anon_key = require_env("SUPABASE_ANON_KEY")
    teacher_pin = os.environ.get("TEACHER_PIN", "").strip()

    tz_plus_5 = timezone(timedelta(hours=5))
    now = datetime.now(tz_plus_5)
    today_str = now.strftime("%Y-%m-%d")
    day_idx = max(0, min(29, (now.date() - START_DATE.date()).days))

    resp = requests.get(
        f"{SUPABASE_URL}/rest/v1/logs",
        params={"log_date": f"eq.{today_str}", "select": "user_name,status"},
        headers={"apikey": anon_key, "Authorization": f"Bearer {anon_key}"},
        timeout=20,
    )
    resp.raise_for_status()
    rows = resp.json()
    done_set = {r["user_name"] for r in rows if r.get("status") == "done"}

    done_lines = []
    missing_lines = []
    for i, name in enumerate(ROSTER):
        juz = ((i + day_idx) % 30) + 1
        if name in done_set:
            done_lines.append(f"{i + 1}. {name} ({juz}-juz)")
        else:
            missing_lines.append(f"{i + 1}. {name} ({juz}-juz)")

    text = (
        f"Qishki Xatmi yakuniy hisobot — {today_str}\n"
        f"Bajarildi: {len(done_lines)}/{len(ROSTER)}\n\n"
        f"O‘qiganlar:\n" + ("\n".join(done_lines) if done_lines else "—") + "\n\n"
        f"O‘qimaganlar ({len(missing_lines)}):\n" + ("\n".join(missing_lines) if missing_lines else "Barchasi yakunladi.")
    )

    tg_resp = requests.post(
        f"https://api.telegram.org/bot{bot_token}/sendMessage",
        json={"chat_id": GROUP_ID, "text": text},
        timeout=20,
    )
    tg_resp.raise_for_status()

    if teacher_pin:
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": TEACHER_ID, "text": f"Ustoz PIN-kodi ({today_str}): {teacher_pin}"},
            timeout=20,
        )


if __name__ == "__main__":
    main()
