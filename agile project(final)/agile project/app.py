# GymPro — Combined 4-Sprint Application
# Sprint 1: Member Management (Register / Login)
# Sprint 2: Membership Plans & Billing
# Sprint 3: Class & Activity Scheduling
# Sprint 4: Trainer Assignment & Hour Tracking

import os
import re
import sqlite3
import csv
import io
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, flash, g, redirect, render_template, request, session, url_for, send_file
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "gym.db")
MEMBERS_CSV_PATH = os.path.join(BASE_DIR, "gym_members.csv")
MEMBERSHIP_CSV_PATH = os.path.join(BASE_DIR, "gym_membership.csv")

app = Flask(__name__)
app.config["SECRET_KEY"] = "gympro-secret-change-in-production"


# Example in-memory trainer storage requested for utility function usage.
trainers = []


# ═══════════════════════════════════════════════════════════
#  DATABASE
# ═══════════════════════════════════════════════════════════

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    db = get_db()

    def ensure_column(table_name, column_name, column_def):
        cols = {r["name"] for r in db.execute(f"PRAGMA table_info({table_name})").fetchall()}
        if column_name not in cols:
            db.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_def}")

    # ── Sprint 1: Members ──────────────────────────────────
    db.execute("""
        CREATE TABLE IF NOT EXISTS members (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            email         TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            phone         TEXT NOT NULL,
            address       TEXT NOT NULL,
            preferred_class TEXT,
            role          TEXT NOT NULL DEFAULT 'member',
            joined_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Sprint 2: Membership Plans & Billing ───────────────
    db.execute("""
        CREATE TABLE IF NOT EXISTS membership_plans (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            price         REAL NOT NULL,
            duration_days INTEGER NOT NULL,
            description   TEXT,
            features      TEXT,
            active        INTEGER NOT NULL DEFAULT 1
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS member_memberships (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id      INTEGER NOT NULL REFERENCES members(id),
            plan_id        INTEGER NOT NULL REFERENCES membership_plans(id),
            start_date     DATE NOT NULL,
            end_date       DATE NOT NULL,
            status         TEXT NOT NULL DEFAULT 'active',
            amount_paid    REAL NOT NULL,
            payment_method TEXT NOT NULL DEFAULT 'card',
            created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Sprint 3: Classes & Scheduling ────────────────────
    db.execute("""
        CREATE TABLE IF NOT EXISTS trainers (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL,
            email           TEXT UNIQUE NOT NULL,
            phone           TEXT,
            specializations TEXT,
            hire_date       TEXT,
            status          TEXT NOT NULL DEFAULT 'active',
            password_hash   TEXT,
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS gym_classes (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            description   TEXT,
            duration_mins INTEGER NOT NULL DEFAULT 60,
            max_capacity  INTEGER NOT NULL DEFAULT 20,
            category      TEXT,
            schedule_day  TEXT,
            schedule_time TEXT,
            trainer_id    INTEGER REFERENCES trainers(id),
            active        INTEGER NOT NULL DEFAULT 1,
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS class_registrations (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id     INTEGER NOT NULL REFERENCES members(id),
            class_id      INTEGER NOT NULL REFERENCES gym_classes(id),
            registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status        TEXT NOT NULL DEFAULT 'active',
            UNIQUE(member_id, class_id)
        )
    """)

    # ── Sprint 4: Trainer Assignments & Hours ─────────────
    db.execute("""
        CREATE TABLE IF NOT EXISTS trainer_assignments (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            trainer_id    INTEGER NOT NULL REFERENCES trainers(id),
            class_id      INTEGER NOT NULL REFERENCES gym_classes(id),
            assigned_date DATE NOT NULL,
            start_time    TEXT NOT NULL,
            end_time      TEXT NOT NULL,
            status        TEXT NOT NULL DEFAULT 'scheduled'
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS working_hours (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            trainer_id    INTEGER NOT NULL REFERENCES trainers(id),
            assignment_id INTEGER REFERENCES trainer_assignments(id),
            work_date     DATE NOT NULL,
            hours_worked  REAL NOT NULL,
            description   TEXT,
            recorded_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS member_progress (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id          INTEGER NOT NULL REFERENCES members(id),
            week_no            INTEGER NOT NULL,
            focus_area         TEXT NOT NULL,
            goal               TEXT,
            workouts_completed INTEGER NOT NULL DEFAULT 0,
            status             TEXT NOT NULL DEFAULT 'planned',
            created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(member_id, week_no)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS member_profiles (
            member_id              INTEGER PRIMARY KEY REFERENCES members(id),
            birthday               TEXT,
            age                    INTEGER,
            abonnement_type        TEXT,
            visits_per_week        INTEGER,
            training_days          TEXT,
            attend_group_lesson    INTEGER NOT NULL DEFAULT 0,
            favourite_lessons      TEXT,
            avg_check_in           TEXT,
            avg_check_out          TEXT,
            avg_minutes_in_gym     INTEGER,
            has_drink_subscription INTEGER NOT NULL DEFAULT 0,
            favourite_drinks       TEXT,
            has_personal_training  INTEGER NOT NULL DEFAULT 0,
            personal_trainer_name  TEXT,
            uses_sauna             INTEGER NOT NULL DEFAULT 0,
            created_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Backfill columns for users who already had older sprint schemas.
    ensure_column("members", "preferred_class", "preferred_class TEXT")
    ensure_column("members", "role", "role TEXT NOT NULL DEFAULT 'member'")
    ensure_column("members", "joined_at", "joined_at TEXT")

    ensure_column("membership_plans", "description", "description TEXT")
    ensure_column("membership_plans", "features", "features TEXT")
    ensure_column("membership_plans", "active", "active INTEGER NOT NULL DEFAULT 1")

    ensure_column("member_memberships", "status", "status TEXT NOT NULL DEFAULT 'active'")
    ensure_column("member_memberships", "amount_paid", "amount_paid REAL NOT NULL DEFAULT 0")
    ensure_column("member_memberships", "payment_method", "payment_method TEXT NOT NULL DEFAULT 'card'")
    ensure_column("member_memberships", "created_at", "created_at TEXT")

    ensure_column("trainers", "phone", "phone TEXT")
    ensure_column("trainers", "specializations", "specializations TEXT")
    ensure_column("trainers", "hire_date", "hire_date TEXT")
    ensure_column("trainers", "status", "status TEXT NOT NULL DEFAULT 'active'")
    ensure_column("trainers", "password_hash", "password_hash TEXT")
    ensure_column("trainers", "created_at", "created_at TEXT")

    ensure_column("gym_classes", "description", "description TEXT")
    ensure_column("gym_classes", "duration_mins", "duration_mins INTEGER NOT NULL DEFAULT 60")
    ensure_column("gym_classes", "max_capacity", "max_capacity INTEGER NOT NULL DEFAULT 20")
    ensure_column("gym_classes", "category", "category TEXT")
    ensure_column("gym_classes", "schedule_day", "schedule_day TEXT")
    ensure_column("gym_classes", "schedule_time", "schedule_time TEXT")
    ensure_column("gym_classes", "trainer_id", "trainer_id INTEGER")
    ensure_column("gym_classes", "active", "active INTEGER NOT NULL DEFAULT 1")
    ensure_column("gym_classes", "created_at", "created_at TEXT")

    ensure_column("class_registrations", "registered_at", "registered_at TEXT")
    ensure_column("class_registrations", "status", "status TEXT NOT NULL DEFAULT 'active'")

    ensure_column("trainer_assignments", "status", "status TEXT NOT NULL DEFAULT 'scheduled'")

    ensure_column("working_hours", "assignment_id", "assignment_id INTEGER")
    ensure_column("working_hours", "description", "description TEXT")
    ensure_column("working_hours", "recorded_at", "recorded_at TEXT")

    db.commit()

    # ── Seed: admin account ────────────────────────────────
    if not db.execute("SELECT id FROM members WHERE email=?", ("admin@gym.com",)).fetchone():
        db.execute(
            "INSERT INTO members (name,email,password_hash,phone,address,role) VALUES(?,?,?,?,?,?)",
            ("System Admin", "admin@gym.com", generate_password_hash("Admin@123"),
             "9999999999", "HQ Office", "admin"),
        )

    if not db.execute("SELECT id FROM members WHERE email=?", ("manager@gym.com",)).fetchone():
        db.execute(
            "INSERT INTO members (name,email,password_hash,phone,address,role) VALUES(?,?,?,?,?,?)",
            ("Gym Manager", "manager@gym.com", generate_password_hash("Manager@123"),
             "8888888888", "Operations Desk", "manager"),
        )

    # ── Seed: membership plans ─────────────────────────────
    if db.execute("SELECT COUNT(*) FROM membership_plans").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO membership_plans (name,price,duration_days,description,features) VALUES(?,?,?,?,?)",
            [
                ("Basic",    19.99,  30,  "Gym floor & locker room access",
                 "Gym Floor|Locker Room|Free Parking"),
                ("Standard", 39.99,  30,  "Everything in Basic plus group classes",
                 "Gym Floor|Locker Room|Free Parking|All Group Classes|1 Guest Pass"),
                ("Premium",  69.99,  30,  "Full access including personal training",
                 "Gym Floor|Locker Room|Free Parking|All Group Classes|2 Guest Passes|2x Personal Training|Towel Service"),
                ("Annual",   349.99, 365, "Full Premium access for a full year",
                 "Gym Floor|Locker Room|Free Parking|All Group Classes|4 Guest Passes|4x Personal Training|Towel Service|Priority Booking"),
            ],
        )

    # ── Seed: trainers (always ensure available) ──────────
    db.executemany(
        "INSERT OR IGNORE INTO trainers (name,email,phone,specializations,hire_date) VALUES(?,?,?,?,?)",
        [
            ("James Carter",   "james@gympro.com",   "07700 900001", "Yoga, Mindfulness",         "2022-03-15"),
            ("Sarah Mitchell", "sarah@gympro.com",   "07700 900002", "Weight Training, Cardio",   "2021-06-01"),
            ("Mike Thompson",  "mike@gympro.com",    "07700 900003", "CrossFit, HIIT",             "2023-01-10"),
            ("Emma Wilson",    "emma@gympro.com",    "07700 900004", "Pilates, Stretching",        "2022-09-20"),
            ("David Brown",    "david@gympro.com",   "07700 900005", "Boxing, Kickboxing",         "2020-11-05"),
            ("Lisa Johnson",   "lisa@gympro.com",    "07700 900006", "Zumba, Dance Fitness",       "2023-04-22"),
            ("Ryan Adams",     "ryan@gympro.com",    "07700 900007", "Powerlifting, Strength",     "2021-08-14"),
            ("Sophie Turner",  "sophie@gympro.com",  "07700 900008", "Spin, Cycling",              "2022-12-01"),
            ("Chris Evans",    "chris@gympro.com",   "07700 900009", "Swimming, Aqua Aerobics",    "2020-05-18"),
            ("Nina Patel",     "nina@gympro.com",    "07700 900010", "Nutrition, Body Conditioning", "2023-07-30"),
        ],
    )

    trainer_seed_passwords = {
        "james@gympro.com": "James@123",
        "sarah@gympro.com": "Sarah@123",
        "mike@gympro.com": "Mike@123",
        "emma@gympro.com": "Emma@123",
        "david@gympro.com": "David@123",
        "lisa@gympro.com": "Lisa@123",
        "ryan@gympro.com": "Ryan@123",
        "sophie@gympro.com": "Sophie@123",
        "chris@gympro.com": "Chris@123",
        "nina@gympro.com": "Nina@123",
    }
    for email, password in trainer_seed_passwords.items():
        db.execute(
            "UPDATE trainers SET password_hash=? WHERE email=? AND (password_hash IS NULL OR password_hash='')",
            (generate_password_hash(password), email),
        )

    # ── Seed: classes ──────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM gym_classes").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO gym_classes (name,description,duration_mins,max_capacity,category,schedule_day,schedule_time,trainer_id) VALUES(?,?,?,?,?,?,?,?)",
            [
                ("Morning Yoga",        "Relaxing morning flow",       60, 20, "Mind & Body", "Monday",    "07:00", 1),
                ("HIIT Cardio",         "High intensity intervals",    45, 25, "Cardio",      "Tuesday",   "18:00", 3),
                ("Weight Training",     "Strength building session",   90, 15, "Strength",    "Wednesday", "10:00", 2),
                ("Pilates Core",        "Core strength & flexibility", 55, 18, "Mind & Body", "Thursday",  "09:00", 4),
                ("Boxing Fundamentals", "Technique & conditioning",    60, 12, "Combat",      "Friday",    "17:00", 5),
                ("Spin Cycle",          "Indoor cycling class",        45, 20, "Cardio",      "Saturday",  "08:00", 2),
            ],
        )

    weekly_focuses = [
        "Foundation & onboarding",
        "Attendance consistency",
        "Mobility and recovery",
        "Strength building",
        "Cardio endurance",
        "Technique refinement",
        "Core stability",
        "Progressive overload",
        "Balanced conditioning",
        "Performance review",
        "Habit reinforcement",
        "Final assessment",
    ]

    def ensure_member_progress(member_id, preferred_class, favourite_lessons=None):
        existing = db.execute(
            "SELECT COUNT(*) FROM member_progress WHERE member_id=?",
            (member_id,),
        ).fetchone()[0]
        if existing >= 12:
            return

        base_goal = preferred_class or "General Fitness"
        lesson_focus = favourite_lessons or preferred_class or "General Fitness"
        for week_no, focus_area in enumerate(weekly_focuses, start=1):
            workouts_completed = 2 if week_no <= 4 else 0
            status = "complete" if week_no <= 4 else "planned"
            db.execute(
                """
                INSERT OR IGNORE INTO member_progress
                (member_id, week_no, focus_area, goal, workouts_completed, status)
                VALUES(?,?,?,?,?,?)
                """,
                (
                    member_id,
                    week_no,
                    focus_area,
                    f"Build momentum in {lesson_focus if week_no % 2 == 0 else base_goal}",
                    workouts_completed,
                    status,
                ),
            )

    def sync_membership_plan(member_id, abonnement_type):
        if not abonnement_type:
            return

        plan = db.execute(
            "SELECT id, price, duration_days FROM membership_plans WHERE LOWER(name)=LOWER(?) AND active=1",
            (abonnement_type,),
        ).fetchone()
        if not plan:
            return

        existing_active = db.execute(
            "SELECT id FROM member_memberships WHERE member_id=? AND status='active'",
            (member_id,),
        ).fetchone()
        if existing_active:
            return

        start = date.today()
        end = start + timedelta(days=plan["duration_days"])
        db.execute(
            """
            INSERT INTO member_memberships
            (member_id,plan_id,start_date,end_date,status,amount_paid,payment_method)
            VALUES(?,?,?,?,?,?,?)
            """,
            (member_id, plan["id"], start.isoformat(), end.isoformat(), "active", plan["price"], "imported"),
        )

    def upsert_member_profile(member_id, membership_row):
        if not membership_row:
            return

        db.execute(
            """
            INSERT INTO member_profiles (
                member_id, birthday, age, abonnement_type, visits_per_week, training_days,
                attend_group_lesson, favourite_lessons, avg_check_in, avg_check_out,
                avg_minutes_in_gym, has_drink_subscription, favourite_drinks,
                has_personal_training, personal_trainer_name, uses_sauna
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(member_id) DO UPDATE SET
                birthday=excluded.birthday,
                age=excluded.age,
                abonnement_type=excluded.abonnement_type,
                visits_per_week=excluded.visits_per_week,
                training_days=excluded.training_days,
                attend_group_lesson=excluded.attend_group_lesson,
                favourite_lessons=excluded.favourite_lessons,
                avg_check_in=excluded.avg_check_in,
                avg_check_out=excluded.avg_check_out,
                avg_minutes_in_gym=excluded.avg_minutes_in_gym,
                has_drink_subscription=excluded.has_drink_subscription,
                favourite_drinks=excluded.favourite_drinks,
                has_personal_training=excluded.has_personal_training,
                personal_trainer_name=excluded.personal_trainer_name,
                uses_sauna=excluded.uses_sauna
            """,
            (
                member_id,
                (membership_row.get("birthday") or "").strip() or None,
                int(membership_row.get("Age") or 0) or None,
                (membership_row.get("abonoment_type") or "").strip() or None,
                int(membership_row.get("visit_per_week") or 0) or 0,
                (membership_row.get("days_per_week") or "").strip() or None,
                1 if str(membership_row.get("attend_group_lesson", "")).strip().lower() == "true" else 0,
                (membership_row.get("fav_group_lesson") or "").strip() or None,
                (membership_row.get("avg_time_check_in") or "").strip() or None,
                (membership_row.get("avg_time_check_out") or "").strip() or None,
                int(membership_row.get("avg_time_in_gym") or 0) or 0,
                1 if str(membership_row.get("drink_abo", "")).strip().lower() == "true" else 0,
                (membership_row.get("fav_drink") or "").strip() or None,
                1 if str(membership_row.get("personal_training", "")).strip().lower() == "true" else 0,
                (membership_row.get("name_personal_trainer") or "").strip() or None,
                1 if str(membership_row.get("uses_sauna", "")).strip().lower() == "true" else 0,
            ),
        )
        sync_membership_plan(member_id, (membership_row.get("abonoment_type") or "").strip())

    def import_members_from_csv():
        if not os.path.exists(MEMBERS_CSV_PATH):
            return

        membership_rows = []
        membership_by_id = {}
        if os.path.exists(MEMBERSHIP_CSV_PATH):
            with open(MEMBERSHIP_CSV_PATH, newline="", encoding="utf-8") as membership_file:
                membership_rows = list(csv.DictReader(membership_file))
                for membership_row in membership_rows:
                    row_id_raw = (membership_row.get("id") or "").strip()
                    if not row_id_raw:
                        continue
                    try:
                        membership_by_id[int(row_id_raw)] = membership_row
                    except ValueError:
                        continue

        with open(MEMBERS_CSV_PATH, newline="", encoding="utf-8") as csv_file:
            reader = list(csv.DictReader(csv_file))
            for index, row in enumerate(reader):
                email = (row.get("email") or "").strip().lower()
                if not email:
                    continue

                # Prefer explicit ID mapping from membership CSV; fallback to aligned row position.
                membership_row = membership_by_id.get(index + 1)
                if membership_row is None and index < len(membership_rows):
                    membership_row = membership_rows[index]

                existing = db.execute(
                    "SELECT id, preferred_class FROM members WHERE email=?",
                    (email,),
                ).fetchone()

                preferred_class = (row.get("gym_class") or "").strip()
                if existing:
                    if preferred_class and not existing["preferred_class"]:
                        db.execute(
                            "UPDATE members SET preferred_class=? WHERE id=?",
                            (preferred_class, existing["id"]),
                        )
                    upsert_member_profile(existing["id"], membership_row)
                    ensure_member_progress(
                        existing["id"],
                        preferred_class or existing["preferred_class"],
                        (membership_row or {}).get("fav_group_lesson"),
                    )
                    continue

                raw_hash = (row.get("password_hash") or "").strip()
                password_hash = raw_hash if raw_hash.startswith(("pbkdf2:", "scrypt:")) else generate_password_hash("Member@123")

                db.execute(
                    """
                    INSERT INTO members (name,email,password_hash,phone,address,preferred_class,role)
                    VALUES(?,?,?,?,?,?,?)
                    """,
                    (
                        (row.get("name") or "").strip() or "Gym Member",
                        email,
                        password_hash,
                        (row.get("phone") or "").strip() or "0000000000",
                        (row.get("address") or "").strip() or "Unknown Address",
                        preferred_class,
                        "member",
                    ),
                )
                member_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
                upsert_member_profile(member_id, membership_row)
                ensure_member_progress(member_id, preferred_class, (membership_row or {}).get("fav_group_lesson"))

    import_members_from_csv()

    member_rows = db.execute(
        """
        SELECT m.id, m.preferred_class, mp.favourite_lessons
        FROM members m
        LEFT JOIN member_profiles mp ON mp.member_id=m.id
        WHERE m.role='member'
        """
    ).fetchall()
    for member_row in member_rows:
        ensure_member_progress(member_row["id"], member_row["preferred_class"], member_row["favourite_lessons"])

    db.commit()


# ═══════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════

def validate_password(pw):
    return (len(pw) >= 8
            and bool(re.search(r"[A-Z]", pw))
            and bool(re.search(r"[a-z]", pw))
            and bool(re.search(r"\d", pw)))


def get_current_user():
    uid = session.get("user_id")
    auth_type = session.get("auth_type", "member")
    if not uid:
        return None
    db = get_db()
    if auth_type == "trainer":
        trainer = db.execute(
            "SELECT id,name,email,phone,specializations,hire_date,status FROM trainers WHERE id=?",
            (uid,),
        ).fetchone()
        if trainer:
            return {
                "id": trainer["id"],
                "name": trainer["name"],
                "email": trainer["email"],
                "phone": trainer["phone"],
                "address": trainer["specializations"] or "",
                "preferred_class": trainer["hire_date"] or "",
                "role": "trainer",
                "trainer_status": trainer["status"],
            }
    return db.execute(
        "SELECT id,name,email,phone,address,preferred_class,role FROM members WHERE id=?", (uid,)
    ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            flash("Please login first.", "err")
            return redirect(url_for("home", page="members"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        u = get_current_user()
        if u is None or u["role"] != "admin":
            flash("Admin access required.", "err")
            return redirect(url_for("home"))
        return view(*args, **kwargs)
    return wrapped


def trainer_manager_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        u = get_current_user()
        if u is None or u["role"] not in {"admin", "manager"}:
            flash("Manager or admin access required.", "err")
            return redirect(url_for("home"))
        return view(*args, **kwargs)
    return wrapped


def manager_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        u = get_current_user()
        if u is None or u["role"] != "manager":
            flash("Manager access required.", "err")
            return redirect(url_for("home", page="trainers"))
        return view(*args, **kwargs)
    return wrapped


def member_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        u = get_current_user()
        if u is None or u["role"] != "member":
            flash("Membership plans are available only to member accounts.", "err")
            return redirect(url_for("home", page="members"))
        return view(*args, **kwargs)
    return wrapped


def sync_membership_statuses():
    db = get_db()
    today_iso = date.today().isoformat()
    db.execute(
        "UPDATE member_memberships SET status='expired' WHERE status='active' AND end_date < ?",
        (today_iso,),
    )
    db.commit()


def _to_bool(value):
    return str(value or "").strip().lower() == "true"


def _to_int(value, default=0):
    try:
        return int(str(value or "").strip())
    except ValueError:
        return default


def load_membership_profiles_from_csv():
    """Return profile rows keyed by member email, merged from both CSV files."""
    if not os.path.exists(MEMBERS_CSV_PATH) or not os.path.exists(MEMBERSHIP_CSV_PATH):
        return {}

    with open(MEMBERS_CSV_PATH, newline="", encoding="utf-8") as members_file:
        members_rows = list(csv.DictReader(members_file))

    with open(MEMBERSHIP_CSV_PATH, newline="", encoding="utf-8") as membership_file:
        membership_rows = list(csv.DictReader(membership_file))

    membership_by_id = {}
    for row in membership_rows:
        row_id = _to_int(row.get("id"), 0)
        if row_id > 0:
            membership_by_id[row_id] = row

    profiles_by_email = {}
    for index, member_row in enumerate(members_rows):
        email = (member_row.get("email") or "").strip().lower()
        if not email:
            continue

        membership_row = membership_by_id.get(index + 1)
        if membership_row is None and index < len(membership_rows):
            membership_row = membership_rows[index]
        if membership_row is None:
            continue

        profiles_by_email[email] = {
            "birthday": (membership_row.get("birthday") or "").strip() or None,
            "age": _to_int(membership_row.get("Age"), 0) or None,
            "abonnement_type": (membership_row.get("abonoment_type") or "").strip() or None,
            "visits_per_week": _to_int(membership_row.get("visit_per_week"), 0),
            "training_days": (membership_row.get("days_per_week") or "").strip() or None,
            "attend_group_lesson": _to_bool(membership_row.get("attend_group_lesson")),
            "favourite_lessons": (membership_row.get("fav_group_lesson") or "").strip() or None,
            "avg_check_in": (membership_row.get("avg_time_check_in") or "").strip() or None,
            "avg_check_out": (membership_row.get("avg_time_check_out") or "").strip() or None,
            "avg_minutes_in_gym": _to_int(membership_row.get("avg_time_in_gym"), 0),
            "has_drink_subscription": _to_bool(membership_row.get("drink_abo")),
            "favourite_drinks": (membership_row.get("fav_drink") or "").strip() or None,
            "has_personal_training": _to_bool(membership_row.get("personal_training")),
            "personal_trainer_name": (membership_row.get("name_personal_trainer") or "").strip() or None,
            "uses_sauna": _to_bool(membership_row.get("uses_sauna")),
        }

    return profiles_by_email


def delete_person_from_members_and_trainers(email):
    db = get_db()
    normalized_email = (email or "").strip().lower()
    summary = {
        "member_deleted": 0,
        "trainer_deleted": 0,
        "member_blocked": 0,
    }

    if not normalized_email:
        return summary

    member = db.execute(
        "SELECT id, role FROM members WHERE email=?",
        (normalized_email,),
    ).fetchone()

    if member:
        if member["role"] in {"admin", "manager"}:
            summary["member_blocked"] = 1
        else:
            mid = member["id"]
            db.execute("DELETE FROM class_registrations WHERE member_id=?", (mid,))
            db.execute("DELETE FROM member_memberships WHERE member_id=?", (mid,))
            db.execute("DELETE FROM member_progress WHERE member_id=?", (mid,))
            db.execute("DELETE FROM member_profiles WHERE member_id=?", (mid,))
            db.execute("DELETE FROM members WHERE id=?", (mid,))
            summary["member_deleted"] = 1

    trainer = db.execute(
        "SELECT id FROM trainers WHERE email=?",
        (normalized_email,),
    ).fetchone()

    if trainer:
        tid = trainer["id"]
        db.execute("UPDATE gym_classes SET trainer_id=NULL WHERE trainer_id=?", (tid,))
        db.execute("DELETE FROM working_hours WHERE trainer_id=?", (tid,))
        db.execute("DELETE FROM trainer_assignments WHERE trainer_id=?", (tid,))
        db.execute("DELETE FROM trainers WHERE id=?", (tid,))
        summary["trainer_deleted"] = 1

    db.commit()
    return summary


def parse_specializations(raw_text):
    return {
        part.strip().lower()
        for part in re.split(r"[,/;|]", raw_text or "")
        if part.strip()
    }


def add_trainer(name, email, password_hash, phone, address):
    trainer = {
        "name": name,
        "email": email,
        "password_hash": password_hash,
        "phone": phone,
        "address": address,
    }
    trainers.append(trainer)
    return "Trainer added successfully"


# ═══════════════════════════════════════════════════════════
#  HOME — single route, all pages
# ═══════════════════════════════════════════════════════════

@app.route("/")
def home():
    user = get_current_user()
    db   = get_db()
    sync_membership_statuses()
    csv_profiles_by_email = load_membership_profiles_from_csv()

    page = request.args.get("page", "trainers" if user and user["role"] == "trainer" else "dashboard" if user else "members")
    allowed_pages = {"dashboard", "members", "plans", "classes", "trainers"}
    if user and user["role"] == "admin":
        allowed_pages |= {"add-trainer", "working-hours"}
    elif user and user["role"] == "manager":
        allowed_pages |= {"add-trainer", "working-hours"}
    elif user and user["role"] == "trainer":
        allowed_pages = {"trainers"}

    if page not in allowed_pages:
        page = "trainers" if user and user["role"] == "trainer" else "dashboard" if user else "members"

    if page == "add-trainer" and (user is None or user["role"] != "manager"):
        flash("Only manager can access this section.", "err")
        return redirect(url_for("home", page="trainers"))

    if page == "working-hours" and (user is None or user["role"] != "admin"):
        flash("Only admin can access this section.", "err")
        return redirect(url_for("home", page="trainers"))

    if page == "plans" and (user is None or user["role"] != "member"):
        flash("Membership plans are available only to member accounts.", "err")
        return redirect(url_for("home", page="members"))

    if not user and page != "members":
        flash("Please login to access that page.", "err")
        return redirect(url_for("home", page="members"))

    # ── Always-needed data ─────────────────────────────────
    plans = db.execute(
        "SELECT * FROM membership_plans WHERE active=1 ORDER BY price"
    ).fetchall()

    classes = db.execute("""
        SELECT c.*, t.name AS trainer_name,
               (SELECT COUNT(*) FROM class_registrations r
                WHERE r.class_id=c.id AND r.status='active') AS enrolled
        FROM gym_classes c
        LEFT JOIN trainers t ON c.trainer_id=t.id
        WHERE c.active=1
        ORDER BY c.schedule_day, c.schedule_time
    """).fetchall()
    category_by_key = {}
    for cls in classes:
        raw_category = (cls["category"] or "").strip()
        if raw_category:
            category_by_key.setdefault(raw_category.lower(), raw_category)
    class_categories = [category_by_key[k] for k in sorted(category_by_key)]

    my_membership = None
    my_reg_ids    = set()
    my_payment_history = []
    member_progress = []
    member_profile = None

    if user:
        my_membership = db.execute("""
            SELECT mm.*, mp.name AS plan_name, mp.price, mp.features
            FROM member_memberships mm
            JOIN membership_plans mp ON mm.plan_id=mp.id
            WHERE mm.member_id=? AND mm.status='active'
            ORDER BY mm.end_date DESC LIMIT 1
        """, (user["id"],)).fetchone()

        regs = db.execute(
            "SELECT class_id FROM class_registrations WHERE member_id=? AND status='active'",
            (user["id"],)
        ).fetchall()
        my_reg_ids = {r["class_id"] for r in regs}

        if user["role"] == "member":
            member_profile = csv_profiles_by_email.get((user["email"] or "").strip().lower())
            my_payment_history = db.execute(
                """
                SELECT mm.start_date, mm.end_date, mm.status, mm.amount_paid, mm.payment_method, mm.created_at,
                       mp.name AS plan_name
                FROM member_memberships mm
                JOIN membership_plans mp ON mm.plan_id=mp.id
                WHERE mm.member_id=?
                ORDER BY mm.created_at DESC
                """,
                (user["id"],),
            ).fetchall()
            member_progress = db.execute(
                """
                SELECT week_no, focus_area, goal, workouts_completed, status
                FROM member_progress
                WHERE member_id=?
                ORDER BY week_no
                """,
                (user["id"],),
            ).fetchall()

    # ── Admin-only data ────────────────────────────────────
    members      = []
    all_plans    = []
    billing_rows = []
    trainers     = []
    assignments  = []
    hours_data   = []
    trainer_assignments = []
    trainer_hours = 0
    stats        = {}

    if user and user["role"] == "admin":
        member_rows = db.execute(
            """
            SELECT m.id,m.name,m.email,m.phone,m.address,m.preferred_class,m.role,m.joined_at
            FROM members m
            ORDER BY m.id DESC
            """
        ).fetchall()
        members = []
        for member_row in member_rows:
            member_dict = dict(member_row)
            csv_profile = csv_profiles_by_email.get((member_dict.get("email") or "").strip().lower(), {})
            member_dict["abonnement_type"] = csv_profile.get("abonnement_type")
            member_dict["favourite_lessons"] = csv_profile.get("favourite_lessons")
            members.append(member_dict)

        all_plans = db.execute("SELECT * FROM membership_plans ORDER BY price").fetchall()

        billing_rows = db.execute("""
            SELECT mm.id, m.name AS member_name, mp.name AS plan_name,
                   mm.start_date, mm.end_date, mm.status,
                   mm.amount_paid, mm.payment_method, mm.created_at
            FROM member_memberships mm
            JOIN members m ON mm.member_id=m.id
            JOIN membership_plans mp ON mm.plan_id=mp.id
            ORDER BY mm.created_at DESC LIMIT 50
        """).fetchall()

        stats = {
            "members":     db.execute("SELECT COUNT(*) FROM members WHERE role='member'").fetchone()[0],
            "memberships": db.execute("SELECT COUNT(*) FROM member_memberships WHERE status='active'").fetchone()[0],
            "classes":     db.execute("SELECT COUNT(*) FROM gym_classes WHERE active=1").fetchone()[0],
            "trainers":    db.execute("SELECT COUNT(*) FROM trainers WHERE status='active'").fetchone()[0],
            "total_hours": db.execute("SELECT COALESCE(ROUND(SUM(hours_worked),1),0) FROM working_hours").fetchone()[0],
            "revenue":     db.execute("SELECT COALESCE(ROUND(SUM(amount_paid),2),0) FROM member_memberships WHERE status='active'").fetchone()[0],
        }

    if user and user["role"] in {"admin", "manager"}:
        trainers = db.execute("SELECT * FROM trainers ORDER BY name").fetchall()

        assignments = db.execute("""
            SELECT ta.id, tr.name AS trainer, c.name AS class_name,
                   ta.assigned_date, ta.start_time, ta.end_time, ta.status
            FROM trainer_assignments ta
            JOIN trainers tr ON ta.trainer_id=tr.id
            JOIN gym_classes c ON ta.class_id=c.id
            ORDER BY ta.assigned_date DESC, ta.start_time
            LIMIT 40
        """).fetchall()

        hours_data = db.execute("""
            SELECT t.name AS trainer_name, t.specializations,
                   COALESCE(ROUND(SUM(wh.hours_worked),2), 0) AS total_hours,
                   COUNT(DISTINCT ta.id) AS classes_taught
            FROM trainers t
            LEFT JOIN working_hours wh ON t.id=wh.trainer_id
            LEFT JOIN trainer_assignments ta ON wh.assignment_id=ta.id
            GROUP BY t.id ORDER BY total_hours DESC
        """).fetchall()
    elif user and user["role"] == "trainer":
        trainers = db.execute("SELECT * FROM trainers WHERE id=?", (user["id"],)).fetchall()
        trainer_assignments = db.execute("""
            SELECT ta.id,
                   c.id AS class_id,
                   c.name AS class_name,
                   c.category,
                   c.schedule_day,
                   c.schedule_time,
                   ta.assigned_date,
                   ta.start_time,
                   ta.end_time,
                   ta.status,
                   COALESCE((
                       SELECT COUNT(*)
                       FROM class_registrations r
                       WHERE r.class_id=c.id AND r.status='active'
                   ), 0) AS enrolled,
                   COALESCE((
                       SELECT GROUP_CONCAT(m.name, ', ')
                       FROM class_registrations r
                       JOIN members m ON r.member_id=m.id
                       WHERE r.class_id=c.id AND r.status='active'
                       ORDER BY m.name
                   ), '') AS member_names
            FROM trainer_assignments ta
            JOIN gym_classes c ON ta.class_id=c.id
            WHERE ta.trainer_id=?
            ORDER BY ta.assigned_date DESC, ta.start_time
            LIMIT 40
        """, (user["id"],)).fetchall()
        trainer_hours = db.execute(
            "SELECT COALESCE(ROUND(SUM(hours_worked),2), 0) FROM working_hours WHERE trainer_id=?",
            (user["id"],),
        ).fetchone()[0]

    return render_template("index.html",
        user=user,
        active_page=page,
        plans=plans,
        all_plans=all_plans,
        my_membership=my_membership,
        my_reg_ids=my_reg_ids,
        my_payment_history=my_payment_history,
        member_progress=member_progress,
        member_profile=member_profile,
        classes=classes,
        members=members,
        billing_rows=billing_rows,
        trainers=trainers,
        assignments=assignments,
        hours_data=hours_data,
        trainer_assignments=trainer_assignments,
        trainer_hours=trainer_hours,
        stats=stats,
        class_categories=class_categories,
        today=date.today().isoformat(),
    )


@app.route("/index.html")
@app.route("/MAIN.html")
def home_compat():
    return redirect(url_for("home", page=request.args.get("page", "members")))


# ═══════════════════════════════════════════════════════════
#  SPRINT 1 — Member Management
# ═══════════════════════════════════════════════════════════

@app.route("/register", methods=["POST"])
def register():
    name    = request.form.get("name", "").strip()
    email   = request.form.get("email", "").strip().lower()
    pw      = request.form.get("password", "")
    phone   = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()

    if not all([name, email, pw, phone, address]):
        flash("All fields are required.", "err")
        return redirect(url_for("home", page="members"))

    if not validate_password(pw):
        flash("Password needs 8+ characters with upper, lower and a digit.", "err")
        return redirect(url_for("home", page="members"))

    db = get_db()
    if db.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone():
        flash("An account with that email already exists.", "err")
        return redirect(url_for("home", page="members"))

    db.execute(
        "INSERT INTO members (name,email,password_hash,phone,address) VALUES(?,?,?,?,?)",
        (name, email, generate_password_hash(pw), phone, address),
    )
    db.commit()
    flash("Registered successfully! Please login.", "ok")
    return redirect(url_for("home", page="members"))


@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    pw    = request.form.get("password", "")
    db    = get_db()

    # Try member login first
    member = db.execute(
        "SELECT id,name,password_hash FROM members WHERE email=?", (email,)
    ).fetchone()

    if member is not None and check_password_hash(member["password_hash"], pw):
        session["user_id"] = member["id"]
        session["auth_type"] = "member"
        flash(f"Welcome back, {member['name']}!", "ok")
        return redirect(url_for("home", page="dashboard"))

    # Try trainer login
    trainer = db.execute(
        "SELECT id,name,password_hash,status FROM trainers WHERE email=?",
        (email,),
    ).fetchone()

    if trainer is not None and trainer["status"] == "active" and trainer["password_hash"] and check_password_hash(trainer["password_hash"], pw):
        session["user_id"] = trainer["id"]
        session["auth_type"] = "trainer"
        flash(f"Welcome, Trainer {trainer['name']}!", "ok")
        return redirect(url_for("home", page="trainers"))

    # No match found
    flash("Invalid email or password.", "err")
    return redirect(url_for("home", page="members"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Logged out securely.", "ok")
    return redirect(url_for("home", page="members"))


@app.route("/update-profile", methods=["POST"])
@login_required
def update_profile():
    phone   = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    if not phone or not address:
        flash("Phone and address are required.", "err")
        return redirect(url_for("home", page="members"))
    user = get_current_user()
    db   = get_db()
    db.execute("UPDATE members SET phone=?,address=? WHERE id=?", (phone, address, user["id"]))
    db.commit()
    flash("Profile updated.", "ok")
    return redirect(url_for("home", page="members"))


@app.route("/admin/members/delete/<int:mid>", methods=["POST"])
@admin_required
def delete_member(mid):
    db = get_db()
    m  = db.execute("SELECT role FROM members WHERE id=?", (mid,)).fetchone()
    if not m:
        flash("Member not found.", "err")
    elif m["role"] in {"admin", "manager"}:
        flash("Cannot delete privileged accounts.", "err")
    else:
        db.execute("DELETE FROM class_registrations WHERE member_id=?", (mid,))
        db.execute("DELETE FROM member_memberships WHERE member_id=?", (mid,))
        db.execute("DELETE FROM member_progress WHERE member_id=?", (mid,))
        db.execute("DELETE FROM member_profiles WHERE member_id=?", (mid,))
        db.execute("DELETE FROM members WHERE id=?", (mid,))
        db.commit()
        flash("Member removed.", "ok")
    return redirect(url_for("home", page="members"))


@app.route("/admin/people/delete", methods=["POST"])
@admin_required
def delete_person_everywhere():
    email = request.form.get("email", "").strip().lower()
    if not email:
        flash("Email is required.", "err")
        return redirect(url_for("home", page="members"))

    summary = delete_person_from_members_and_trainers(email)

    if summary["member_deleted"] == 0 and summary["trainer_deleted"] == 0 and summary["member_blocked"] == 0:
        flash("No matching member or trainer found for that email.", "err")
    else:
        messages = []
        if summary["member_deleted"]:
            messages.append("member deleted")
        if summary["trainer_deleted"]:
            messages.append("trainer deleted")
        if summary["member_blocked"]:
            messages.append("privileged member not deleted")
        flash(f"Delete result: {', '.join(messages)}.", "ok")

    return redirect(url_for("home", page="members"))


# ═══════════════════════════════════════════════════════════
#  SPRINT 2 — Membership Plans & Billing
# ═══════════════════════════════════════════════════════════

@app.route("/plans/subscribe", methods=["POST"])
@member_required
def subscribe_plan():
    plan_id = request.form.get("plan_id", "").strip()
    payment = request.form.get("payment_method", "card").strip()

    if not plan_id:
        flash("Please select a plan.", "err")
        return redirect(url_for("home", page="plans"))

    db   = get_db()
    plan = db.execute(
        "SELECT * FROM membership_plans WHERE id=? AND active=1", (plan_id,)
    ).fetchone()
    if not plan:
        flash("Plan not found.", "err")
        return redirect(url_for("home", page="plans"))

    user = get_current_user()
    db.execute(
        "UPDATE member_memberships SET status='cancelled' WHERE member_id=? AND status='active'",
        (user["id"],),
    )
    start = date.today()
    end   = start + timedelta(days=plan["duration_days"])
    db.execute(
        "INSERT INTO member_memberships (member_id,plan_id,start_date,end_date,amount_paid,payment_method) VALUES(?,?,?,?,?,?)",
        (user["id"], plan["id"], start.isoformat(), end.isoformat(), plan["price"], payment),
    )
    db.commit()
    flash(f"Subscribed to {plan['name']} plan! Valid until {end}.", "ok")
    return redirect(url_for("home", page="plans"))


@app.route("/admin/plans/add", methods=["POST"])
@admin_required
def add_plan():
    name     = request.form.get("name", "").strip()
    price    = request.form.get("price", "").strip()
    days     = request.form.get("duration_days", "").strip()
    desc     = request.form.get("description", "").strip()
    features = request.form.get("features", "").strip()

    if not all([name, price, days]):
        flash("Name, price and duration are required.", "err")
        return redirect(url_for("home", page="plans"))
    try:
        price = float(price)
        days  = int(days)
    except ValueError:
        flash("Price and duration must be valid numbers.", "err")
        return redirect(url_for("home", page="plans"))

    get_db().execute(
        "INSERT INTO membership_plans (name,price,duration_days,description,features) VALUES(?,?,?,?,?)",
        (name, price, days, desc, features),
    )
    get_db().commit()
    flash(f"Plan '{name}' added.", "ok")
    return redirect(url_for("home", page="plans"))


@app.route("/admin/plans/delete/<int:pid>", methods=["POST"])
@admin_required
def delete_plan(pid):
    db = get_db()
    db.execute("UPDATE membership_plans SET active=0 WHERE id=?", (pid,))
    db.commit()
    flash("Plan deactivated.", "ok")
    return redirect(url_for("home", page="plans"))


# ═══════════════════════════════════════════════════════════
#  SPRINT 3 — Class & Activity Scheduling
# ═══════════════════════════════════════════════════════════

@app.route("/classes/register/<int:cid>", methods=["POST"])
@login_required
def register_class(cid):
    db   = get_db()
    user = get_current_user()

    cls = db.execute(
        "SELECT * FROM gym_classes WHERE id=? AND active=1", (cid,)
    ).fetchone()
    if not cls:
        flash("Class not found.", "err")
        return redirect(url_for("home", page="classes"))

    enrolled = db.execute(
        "SELECT COUNT(*) FROM class_registrations WHERE class_id=? AND status='active'", (cid,)
    ).fetchone()[0]
    if enrolled >= cls["max_capacity"]:
        flash("This class is full.", "err")
        return redirect(url_for("home", page="classes"))

    existing = db.execute(
        "SELECT id,status FROM class_registrations WHERE member_id=? AND class_id=?",
        (user["id"], cid),
    ).fetchone()

    if existing:
        if existing["status"] == "active":
            flash("You are already registered for this class.", "err")
        else:
            db.execute(
                "UPDATE class_registrations SET status='active' WHERE id=?",
                (existing["id"],),
            )
            db.commit()
            flash(f"Re-registered for {cls['name']}.", "ok")
    else:
        db.execute(
            "INSERT INTO class_registrations (member_id,class_id) VALUES(?,?)",
            (user["id"], cid),
        )
        db.commit()
        flash(f"Registered for {cls['name']}!", "ok")

    return redirect(url_for("home", page="classes"))


@app.route("/classes/cancel/<int:cid>", methods=["POST"])
@login_required
def cancel_class(cid):
    user = get_current_user()
    db   = get_db()
    db.execute(
        "UPDATE class_registrations SET status='cancelled' WHERE member_id=? AND class_id=?",
        (user["id"], cid),
    )
    db.commit()
    flash("Class registration cancelled.", "ok")
    return redirect(url_for("home", page="classes"))


@app.route("/admin/classes/add", methods=["POST"])
@trainer_manager_required
def add_class():
    name       = request.form.get("name", "").strip()
    desc       = request.form.get("description", "").strip()
    duration   = request.form.get("duration_mins", "60").strip()
    capacity   = request.form.get("max_capacity", "20").strip()
    category   = request.form.get("category", "").strip()
    day        = request.form.get("schedule_day", "").strip()
    time_      = request.form.get("schedule_time", "").strip()
    trainer_id = request.form.get("trainer_id", "").strip() or None

    if not name:
        flash("Class name is required.", "err")
        return redirect(url_for("home", page="classes"))
    try:
        duration = int(duration)
        capacity = int(capacity)
    except ValueError:
        flash("Duration and capacity must be numbers.", "err")
        return redirect(url_for("home", page="classes"))

    db = get_db()
    db.execute(
        "INSERT INTO gym_classes (name,description,duration_mins,max_capacity,category,schedule_day,schedule_time,trainer_id) VALUES(?,?,?,?,?,?,?,?)",
        (name, desc, duration, capacity, category, day, time_, trainer_id),
    )
    db.commit()
    flash(f"Class '{name}' added.", "ok")
    return redirect(url_for("home", page="classes"))


@app.route("/admin/classes/delete/<int:cid>", methods=["POST"])
@admin_required
def delete_class(cid):
    db = get_db()
    db.execute("UPDATE gym_classes SET active=0 WHERE id=?", (cid,))
    db.commit()
    flash("Class removed.", "ok")
    return redirect(url_for("home", page="classes"))


# ═══════════════════════════════════════════════════════════
#  SPRINT 4 — Trainer Assignment & Hour Tracking
# ═══════════════════════════════════════════════════════════

@app.route("/admin/trainers/add", methods=["POST"], endpoint="add_trainer")
@manager_required
def add_trainer_route():
    name  = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    specs = request.form.get("specializations", "").strip()
    hire  = request.form.get("hire_date", date.today().isoformat()).strip()

    if not name or not email or not password:
        flash("Name, email and password are required.", "err")
        return redirect(url_for("home", page="trainers"))

    if not validate_password(password):
        flash("Password needs 8+ characters with upper, lower and a digit.", "err")
        return redirect(url_for("home", page="add-trainer"))

    db = get_db()
    if db.execute("SELECT id FROM trainers WHERE email=?", (email,)).fetchone():
        flash("A trainer with that email already exists.", "err")
        return redirect(url_for("home", page="trainers"))

    db.execute(
        "INSERT INTO trainers (name,email,phone,specializations,hire_date,password_hash) VALUES(?,?,?,?,?,?)",
        (name, email, phone, specs, hire, generate_password_hash(password)),
    )
    add_trainer(name, email, generate_password_hash(password), phone, address)
    db.commit()
    flash(f"Trainer '{name}' added.", "ok")
    return redirect(url_for("home", page="add-trainer"))


@app.route("/admin/trainers/delete/<int:tid>", methods=["POST"])
@trainer_manager_required
def delete_trainer(tid):
    db = get_db()
    db.execute("UPDATE trainers SET status='inactive' WHERE id=?", (tid,))
    db.commit()
    flash("Trainer deactivated.", "ok")
    return redirect(url_for("home", page="trainers"))


@app.route("/admin/assignments/add", methods=["POST"])
@trainer_manager_required
def add_assignment():
    trainer_id = request.form.get("trainer_id", "").strip()
    class_id   = request.form.get("class_id", "").strip()
    adate      = request.form.get("assigned_date", "").strip()
    start      = request.form.get("start_time", "").strip()
    end        = request.form.get("end_time", "").strip()

    if not all([trainer_id, class_id, adate, start, end]):
        flash("All assignment fields are required.", "err")
        return redirect(url_for("home", page="trainers"))

    try:
        trainer_id = int(trainer_id)
        class_id   = int(class_id)
    except ValueError:
        flash("Invalid trainer or class selection.", "err")
        return redirect(url_for("home", page="trainers"))

    db = get_db()

    cls = db.execute(
        "SELECT id,name,category FROM gym_classes WHERE id=? AND active=1", (class_id,)
    ).fetchone()
    if not cls:
        flash("Selected class is not available.", "err")
        return redirect(url_for("home", page="trainers"))

    trainer = db.execute(
        "SELECT id,name,specializations,status FROM trainers WHERE id=?", (trainer_id,)
    ).fetchone()
    if not trainer:
        flash("Selected trainer was not found.", "err")
        return redirect(url_for("home", page="trainers"))

    if trainer["status"] != "active":
        flash("Selected trainer is inactive.", "err")
        return redirect(url_for("home", page="trainers"))

    class_category = (cls["category"] or "").strip().lower()
    if class_category:
        specs = parse_specializations(trainer["specializations"])
        if class_category not in specs:
            flash(f"{trainer['name']} is not specialized for {cls['category']} classes.", "err")
            return redirect(url_for("home", page="trainers"))

    # Check for scheduling conflict
    conflict = db.execute("""
        SELECT COUNT(*) FROM trainer_assignments
        WHERE trainer_id=? AND assigned_date=?
        AND start_time < ? AND end_time > ?
    """, (trainer_id, adate, end, start)).fetchone()[0]

    if conflict:
        flash("Trainer already has a class scheduled at that time.", "err")
        return redirect(url_for("home", page="trainers"))

    db.execute(
        "INSERT INTO trainer_assignments (trainer_id,class_id,assigned_date,start_time,end_time) VALUES(?,?,?,?,?)",
        (trainer_id, class_id, adate, start, end),
    )
    assignment_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]

    # Auto-record hours from time range
    try:
        fmt = "%H:%M"
        hrs = (datetime.strptime(end, fmt) - datetime.strptime(start, fmt)).seconds / 3600
    except Exception:
        hrs = 1.0

    db.execute(
        "INSERT INTO working_hours (trainer_id,assignment_id,work_date,hours_worked,description) VALUES(?,?,?,?,?)",
        (trainer_id, assignment_id, adate, round(hrs, 2), "Auto-recorded from class assignment"),
    )
    db.commit()
    flash("Assignment created and hours recorded automatically.", "ok")
    return redirect(url_for("home", page="trainers"))


@app.route("/api/trainers/availability")
@trainer_manager_required
def trainers_availability():
    category = request.args.get("category", "").strip().lower()
    adate = request.args.get("assigned_date", "").strip()
    start = request.args.get("start_time", "").strip()
    end = request.args.get("end_time", "").strip()

    db = get_db()
    rows = db.execute("SELECT id,name,specializations,status FROM trainers ORDER BY name").fetchall()

    results = []
    for t in rows:
        specs = parse_specializations(t["specializations"])
        match = True if not category else category in specs

        available = t["status"] == "active"
        if available and adate and start and end:
            conflict = db.execute(
                """
                SELECT COUNT(*) FROM trainer_assignments
                WHERE trainer_id=? AND assigned_date=?
                AND start_time < ? AND end_time > ?
                """,
                (t["id"], adate, end, start),
            ).fetchone()[0]
            available = conflict == 0

        status_text = "available" if available else "not available"
        results.append({
            "id": t["id"],
            "name": t["name"],
            "specializations": t["specializations"] or "",
            "trainer_status": t["status"],
            "category_match": match,
            "available": available,
            "availability": status_text,
        })

    return {"trainers": results}


@app.route("/admin/hours/add", methods=["POST"])
@trainer_manager_required
def add_hours():
    trainer_id = request.form.get("trainer_id", "").strip()
    work_date  = request.form.get("work_date", "").strip()
    hours      = request.form.get("hours_worked", "").strip()
    desc       = request.form.get("description", "Manual entry").strip()

    if not all([trainer_id, work_date, hours]):
        flash("Trainer, date and hours are required.", "err")
        return redirect(url_for("home", page="trainers"))

    try:
        hours = float(hours)
        if hours <= 0:
            raise ValueError
    except ValueError:
        flash("Hours must be a positive number.", "err")
        return redirect(url_for("home", page="trainers"))

    db = get_db()
    db.execute(
        "INSERT INTO working_hours (trainer_id,work_date,hours_worked,description) VALUES(?,?,?,?)",
        (int(trainer_id), work_date, hours, desc),
    )
    db.commit()
    flash("Working hours recorded.", "ok")
    return redirect(url_for("home", page="working-hours"))


@app.route("/admin/reports/trainers/export")
@admin_required
def export_trainer_hours_report():
    db = get_db()
    rows = db.execute(
        """
        SELECT t.name AS trainer_name, t.specializations,
               COALESCE(ROUND(SUM(wh.hours_worked),2), 0) AS total_hours,
               COUNT(DISTINCT ta.id) AS classes_taught
        FROM trainers t
        LEFT JOIN working_hours wh ON t.id=wh.trainer_id
        LEFT JOIN trainer_assignments ta ON wh.assignment_id=ta.id
        GROUP BY t.id
        ORDER BY total_hours DESC, trainer_name ASC
        """
    ).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Trainer", "Specializations", "Total Hours", "Classes Taught"])
    for row in rows:
        writer.writerow([row["trainer_name"], row["specializations"] or "", row["total_hours"], row["classes_taught"]])
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"trainer_hours_report_{date.today().isoformat()}.csv",
    )


# ═══════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True, port=5000)
