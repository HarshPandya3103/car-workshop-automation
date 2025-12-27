import sqlite3
from datetime import datetime

DB_NAME = "workshop.db"

# ================= CONNECTION =================
def get_connection():
    return sqlite3.connect(DB_NAME)

# ================= INIT DB =================
def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            mobile TEXT,
            car_name TEXT,
            fuel_type TEXT,
            issue_type TEXT,
            date TEXT,
            start_time TEXT,
            end_time TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ================= CONFIG =================
WORK_START = "10:00"
WORK_END = "19:00"
SLOT_DURATION = 30      # minutes
MAX_PER_SLOT = 2        # max cars per slot

# ================= HELPERS =================
def time_to_minutes(t):
    h, m = map(int, t.split(":"))
    return h * 60 + m

def minutes_to_time(m):
    return f"{m//60:02d}:{m%60:02d}"

# ================= AVAILABLE SLOTS =================
def get_available_slots(date):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT start_time, COUNT(*)
        FROM appointments
        WHERE date = ?
        GROUP BY start_time
    """, (date,))
    booked = {row[0]: row[1] for row in cur.fetchall()}
    conn.close()

    slots = []
    start_min = time_to_minutes(WORK_START)
    end_min = time_to_minutes(WORK_END)

    today = datetime.now().strftime("%Y-%m-%d")
    now_minutes = time_to_minutes(datetime.now().strftime("%H:%M"))

    cur_min = start_min
    while cur_min + SLOT_DURATION <= end_min:
        st = minutes_to_time(cur_min)
        et = minutes_to_time(cur_min + SLOT_DURATION)

        # 🔥 Hide past slots for today
        if date == today and cur_min <= now_minutes:
            cur_min += SLOT_DURATION
            continue

        # 🔥 Slot capacity check
        if booked.get(st, 0) < MAX_PER_SLOT:
            slots.append((st, et))

        cur_min += SLOT_DURATION

    return slots

# ================= SAVE BOOKING =================
def save_booking(data):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO appointments
        (customer_name, mobile, car_name, fuel_type, issue_type, date, start_time, end_time)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["name"],
        data["mobile"],
        data["car"],
        data["fuel"],
        data["issue"],
        data["date"],
        data["start"],
        data["end"]
    ))

    conn.commit()
    conn.close()

# ================= FIRST FUTURE BOOKING =================
def get_future_booking_by_mobile(mobile):
    today = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, date, start_time, end_time
        FROM appointments
        WHERE mobile = ? AND date >= ?
        ORDER BY date, start_time
        LIMIT 1
    """, (mobile, today))

    row = cur.fetchone()
    conn.close()
    return row

# ================= ALL FUTURE BOOKINGS =================
def get_all_future_bookings_by_mobile(mobile):
    today = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, date, start_time, end_time, issue_type
        FROM appointments
        WHERE mobile = ? AND date >= ?
        ORDER BY date, start_time
    """, (mobile, today))

    rows = cur.fetchall()
    conn.close()
    return rows

# ================= DELETE BOOKING =================
def delete_booking_by_id(booking_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM appointments WHERE id = ?", (booking_id,))
    conn.commit()
    conn.close()
