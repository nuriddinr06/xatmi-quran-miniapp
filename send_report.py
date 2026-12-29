import os
from datetime import datetime, timedelta, timezone
import requests

TZ_TASHKENT = timezone(timedelta(hours=5))
USERS = [
    "Sodiqov Dostonbek", "Abduvosiyev Adhamjon", "Asqarov Muhammadyusuf", "Ismoilov Abduraxim",
    "Mamatoyirov Ibrohimjon", "Maxmudov Muxriddin", "Muhammadov Komronbek", "Muxtorov Adhamjon",
    "Mo'ydinov Muhammadqodir", "Normurodov Abubakr", "Nurullayev Abdulbosit", "Raxmonaliyev Nuriddin",
    "Siddiqov Abdulatif", "Yusupjonov Abdug'ofur", "Xusanov Shavkatbek", "Abdusalomov Abduvahob",
    "Abdug'aniyev Xabibullo", "Aminboyev Abdullatif", "Axmadjonov Abdullox", "Kamoliddinov Ismoiljon",
    "Maxammadkarimov Muxammadiy", "Maxammatjonov Shukirullo", "Maxmudjonov Abdullajon", "Nosirov Omadullo",
    "Qahhorov Lazizjon", "Ro'ziboyev Fazliddin", "Salimov Xondamir", "Usmanov Muxammadrizo",
    "Yusupov Abdulhamid", "Sodiqov Dostonbek (2)",
]
START_DATE = datetime(2026, 12, 28).date()

def main():
    token = os.environ["BOT_TOKEN"]
    chat_id = os.environ["GROUP_CHAT_ID"]
    sb_url = os.environ["SUPABASE_URL"]
    sb_key = os.environ["SUPABASE_ANON_KEY"]

    today = datetime.now(TZ_TASHKENT).strftime("%Y-%m-%d")
    day_idx = max(0, (datetime.now(TZ_TASHKENT).date() - START_DATE).days)

    r = requests.get(
        f"{sb_url}/rest/v1/logs?log_date=eq.{today}&select=user_name,status",
        headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}"},
        timeout=20,
    )
    r.raise_for_status()
    status_map = {row["user_name"]: row["status"] for row in r.json()}

    done, missed = [], []
    for i, name in enumerate(USERS):
        juz = ((i + day_idx) % 30) + 1
        if status_map.get(name) == "done":
            done.append(f"{i+1}. {name} ({juz}-juz)")
        else:
            missed.append(f"Bugun o‘qimapsiz, Hurmatli {name} ({juz}-juz).")

    text = (
        f"❄️ <b>XATMI QUR'ON HISOBOTI — {today} (23:59)</b>\n"
        f"✅ O‘qiganlar ({len(done)}/{len(USERS)}):\n" + ("\n".join(done) or "—") + "\n\n"
        f"❌ O‘qimaganlar ({len(missed)}):\n" + ("\n".join(missed) or "Barchasi o‘qidi!")
    )
    requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
        timeout=20,
    ).raise_for_status()

if __name__ == "__main__":
    main()
