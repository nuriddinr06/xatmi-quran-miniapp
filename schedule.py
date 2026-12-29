from datetime import date, timedelta

START_DATE = date(2026, 12, 28)
TOTAL_DAYS = 30

STUDENTS = [
    "Sodiqov Dostonbek", "Abduvosiyev Adhamjon", "Asqarov Muhammadyusuf",
    "Ismoilov Abduraxim", "Mamatoyirov Ibrohimjon", "Maxmudov Muxriddin",
    "Muhammadov Komronbek", "Muxtorov Adhamjon", "Mo'ydinov Muhammadqodir",
    "Normurodov Abubakr", "Nurullayev Abdulbosit", "Raxmonaliyev Nuriddin",
    "Siddiqov Abdulatif", "Yusupjonov Abdug'ofur", "Xusanov Shavkatbek",
    "Abdusalomov Abduvahob", "Abdug'aniyev Xabibullo", "Aminboyev Abdullatif",
    "Axmadjonov Abdullox", "Kamoliddinov Ismoiljon", "Maxammadkarimov Muxammadiy",
    "Maxammatjonov Shukirullo", "Maxmudjonov Abdullajon", "Nosirov Omadullo",
    "Qahhorov Lazizjon", "Ro'ziboyev Fazliddin", "Salimov Xondamir",
    "Usmanov Muxammadrizo", "Yusupov Abdulhamid",
]

def get_juz_for_user(user_index: int, target_date: date) -> int:
    day_offset = max(0, min(TOTAL_DAYS - 1, (target_date - START_DATE).days))
    return ((day_offset + user_index) % 30) + 1

def date_list():
    return [(START_DATE + timedelta(days=i)).isoformat() for i in range(TOTAL_DAYS)]
