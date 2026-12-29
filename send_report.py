import os
import sys
import time
from datetime import datetime, timedelta, timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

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

START_DATE = datetime(2026, 12, 28, tzinfo=timezone(timedelta(hours=5)))
GROUP_ID = int(os.environ.get("GROUP_CHAT_ID", "-1005939404425"))
TEACHER_ID = 6195052653
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://aquvhfjejdczckbubjag.supabase.co").strip()
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "").strip() or (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFxdXZoZmplamRjemNrYnViamFnIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTg1NDU4ODMsImV4cCI6MjExNDEyMTg4M30.Xw1cDyPk3tXVBy6KEOIfWplsXJh4Sbpplsjlry0cTf4"
)


def require_env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        print(f"ERROR: Missing required env var {name}", file=sys.stderr)
        sys.exit(1)
    return val


def build_session() -> requests.Session:
    retry = Retry(
        total=4,
        connect=4,
        read=4,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "POST"),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"Connection": "close"})
    return session


def tg_post(session: requests.Session, token: str, method: str, payload: dict) -> dict:
    url = f"https://api.telegram.org/bot{token.strip()}/{method}"
    last_err = None
    for attempt in range(1, 5):
        try:
            resp = session.post(url, json=payload, timeout=30)
            data = resp.json() if resp.content else {}
            if resp.ok and data.get("ok"):
                return data
            last_err = f"HTTP {resp.status_code}: {data}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(attempt * 2)
    raise RuntimeError(f"Telegram {method} failed after retries: {last_err}")


def fetch_done_indices(session: requests.Session, date_str: str) -> set[int]:
    last_err = None
    for attempt in range(1, 4):
        try:
            resp = session.get(
                f"{SUPABASE_URL}/rest/v1/logs",
                params={"log_date": f"eq.{date_str}", "status": "eq.done", "select": "user_idx,user_name"},
                headers={
                    "apikey": SUPABASE_ANON_KEY,
                    "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
                },
                timeout=25,
            )
            resp.raise_for_status()
            rows = resp.json()
            done = set()
            for r in rows:
                idx = r.get("user_idx")
                if idx is not None:
                    done.add(int(idx))
            return done
        except Exception as exc:
            last_err = str(exc)
            time.sleep(attempt * 2)
    raise RuntimeError(f"Supabase logs fetch failed: {last_err}")


def main() -> None:
    bot_token = require_env("BOT_TOKEN")
    teacher_pin = os.environ.get("TEACHER_PIN", "").strip()

    tz_plus_5 = timezone(timedelta(hours=5))
    now = datetime.now(tz_plus_5)
    today_str = now.strftime("%Y-%m-%d")
    day_idx = max(0, min(29, (now.date() - START_DATE.date()).days))

    session = build_session()
    done_indices = fetch_done_indices(session, today_str)

    done_lines, missing_lines = [], []
    for i, name in enumerate(ROSTER):
        juz = ((i + day_idx) % 30) + 1
        line = f"{i + 1}. {name} ({juz}-juz)"
        if i in done_indices:
            done_lines.append(line)
        else:
            missing_lines.append(line)

    text = (
        f"Qishki Xatmi yakuniy hisobot — {today_str}\n"
        f"Bajarildi: {len(done_lines)}/{len(ROSTER)}\n\n"
        f"O‘qiganlar:\n" + ("\n".join(done_lines) if done_lines else "—") + "\n\n"
        f"O‘qimaganlar ({len(missing_lines)}):\n" + ("\n".join(missing_lines) if missing_lines else "Barchasi yakunladi.")
    )

    sent = tg_post(session, bot_token, "sendMessage", {"chat_id": GROUP_ID, "text": text})
    msg_id = sent["result"]["message_id"]

    try:
        tg_post(
            session,
            bot_token,
            "pinChatMessage",
            {"chat_id": GROUP_ID, "message_id": msg_id, "disable_notification": True},
        )
    except Exception as exc:
        print(f"WARN: pinChatMessage failed: {exc}", file=sys.stderr)
        tg_post(
            session,
            bot_token,
            "sendMessage",
            {
                "chat_id": TEACHER_ID,
                "text": f"Pin xatosi ({today_str}): guruhda can_pin_messages huquqini tekshiring. {exc}",
            },
        )

    if teacher_pin:
        tg_post(
            session,
            bot_token,
            "sendMessage",
            {"chat_id": TEACHER_ID, "text": f"Ustoz PIN-kodi ({today_str}): {teacher_pin}"},
        )


if __name__ == "__main__":
    main()
