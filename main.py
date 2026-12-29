import os
import sqlite3
from datetime import date
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from schedule import STUDENTS, get_juz_for_user, date_list

DB_PATH = os.getenv("DB_PATH", "xatmi_quran.db")
TEACHER_PIN = os.getenv("TEACHER_PIN", "2027")

app = FastAPI(title="Xatmi Qur'on API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            user_name TEXT NOT NULL,
            log_date TEXT NOT NULL,
            status TEXT NOT NULL,
            PRIMARY KEY (user_name, log_date)
        )
    """)
    conn.commit()
    conn.close()

init_db()

class MarkPayload(BaseModel):
    user_name: str
    log_date: str
    status: str

class TeacherAuth(BaseModel):
    pin: str

@app.get("/api/init")
def api_init():
    dates = date_list()
    today_str = date.today().isoformat()
    if today_str not in dates:
        today_str = dates[0]

    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT user_name, log_date, status FROM logs").fetchall()
    conn.close()
    logs_map = {f"{u}|{d}": s for u, d, s in rows}

    users = [
        {
            "index": i,
            "name": name,
            "today_juz": get_juz_for_user(i, date.fromisoformat(today_str)),
            "done_count": sum(1 for d in dates if logs_map.get(f"{name}|{d}") == "done"),
        }
        for i, name in enumerate(STUDENTS)
    ]
    return {"students": users, "dates": dates, "today": today_str, "logs": logs_map}

@app.post("/api/teacher-login")
def teacher_login(auth: TeacherAuth):
    if auth.pin != TEACHER_PIN:
        raise HTTPException(status_code=401, detail="PIN noto'g'ri")
    return {"ok": True}

@app.post("/api/mark")
def api_mark(payload: MarkPayload):
    if payload.status not in ("done", "missed", "clear"):
        raise HTTPException(status_code=400, detail="Noto'g'ri holat")
    conn = sqlite3.connect(DB_PATH)
    if payload.status == "clear":
        conn.execute("DELETE FROM logs WHERE user_name = ? AND log_date = ?", (payload.user_name, payload.log_date))
    else:
        conn.execute("""
            INSERT INTO logs (user_name, log_date, status) VALUES (?, ?, ?)
            ON CONFLICT(user_name, log_date) DO UPDATE SET status = excluded.status
        """, (payload.user_name, payload.log_date, payload.status))
    conn.commit()
    conn.close()
    return {"ok": True}
