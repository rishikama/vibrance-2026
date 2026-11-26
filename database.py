import os
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "festival.db")


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.executescript(
            """
            CREATE TABLE IF NOT EXISTS Departments (
                department_id INTEGER PRIMARY KEY AUTOINCREMENT,
                department_name TEXT UNIQUE NOT NULL,
                description TEXT,
                color TEXT,
                icon TEXT
            );

            CREATE TABLE IF NOT EXISTS Activities (
                activity_id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_name TEXT NOT NULL,
                department_id INTEGER NOT NULL,
                description TEXT,
                FOREIGN KEY (department_id) REFERENCES Departments(department_id) ON DELETE RESTRICT
            );

            CREATE TABLE IF NOT EXISTS Dependencies (
                dependency_id INTEGER PRIMARY KEY AUTOINCREMENT,
                prerequisite_activity_id INTEGER NOT NULL,
                dependent_activity_id INTEGER NOT NULL,
                FOREIGN KEY (prerequisite_activity_id) REFERENCES Activities(activity_id) ON DELETE CASCADE,
                FOREIGN KEY (dependent_activity_id) REFERENCES Activities(activity_id) ON DELETE CASCADE,
                UNIQUE (prerequisite_activity_id, dependent_activity_id)
            );

            CREATE TABLE IF NOT EXISTS ScheduleHistory (
                schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                schedule_status TEXT NOT NULL,
                department_order TEXT,
                activity_order TEXT,
                generated_at DATETIME
            );

            CREATE TABLE IF NOT EXISTS FestivalSettings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            );
            """
        )

        existing_date = cursor.execute(
            "SELECT setting_value FROM FestivalSettings WHERE setting_key = ?",
            ("festival_date",),
        ).fetchone()
        if not existing_date:
            cursor.execute(
                "INSERT INTO FestivalSettings (setting_key, setting_value) VALUES (?, ?)",
                ("festival_date", "2026-12-18T17:00:00"),
            )

        dept_count = cursor.execute("SELECT COUNT(*) FROM Departments").fetchone()[0]
        if dept_count == 0:
            seed_initial_data(cursor)

        conn.commit()
    finally:
        conn.close()


def seed_initial_data(cursor: sqlite3.Cursor) -> dict:
    departments_seed = [
        (
            "Stage Management",
            "Responsible for preparing the main festival stage and its physical arrangements.",
            "violet",
            "stage",
        ),
        (
            "Sound & Lighting",
            "Handles the audio equipment, microphones and stage lighting.",
            "blue",
            "audio",
        ),
        (
            "Cultural Events",
            "Organizes performances, competitions and cultural programs.",
            "pink",
            "cultural",
        ),
        (
            "Marketing & Publicity",
            "Handles festival promotion, publicity and invitations.",
            "orange",
            "marketing",
        ),
        (
            "Hospitality",
            "Manages guests, accommodation and refreshments.",
            "green",
            "hospitality",
        ),
        (
            "Security & Logistics",
            "Handles entry arrangements, security and crowd management.",
            "red",
            "security",
        ),
        (
            "Technical & IT",
            "Manages online registration, digital passes and technical systems.",
            "cyan",
            "tech",
        ),
    ]

    dept_ids = {}
    for name, desc, color, icon in departments_seed:
        cursor.execute(
            """
            INSERT INTO Departments (department_name, description, color, icon)
            VALUES (?, ?, ?, ?)
            """,
            (name, desc, color, icon),
        )
        dept_ids[name] = cursor.lastrowid

    activities_seed = {
        "Stage Management": [
            ("Stage Framework Installation", "Erect primary truss, risers, and load-bearing stage platform."),
            ("Main Stage Decoration", "Dress stage wings, floral arches, and thematic fascia panels."),
            ("Backdrop and Banner Installation", "Rig high-resolution festival backdrop and side sponsor banners."),
            ("Green Room Preparation", "Ready artist lounges, mirrors, seating, and backstage call boards."),
        ],
        "Sound & Lighting": [
            ("Audio System Installation", "Position line-array speakers, subwoofers, and FOH mixing console."),
            ("Microphone Configuration", "Assign wireless RF frequencies and calibrate vocal and instrument mics."),
            ("Stage Lighting Setup", "Hang moving-head beams, wash fixtures, and DMX lighting controller."),
            ("Final Sound Check", "Run full gain-staging, monitor mixes, and lighting cues before doors open."),
        ],
        "Cultural Events": [
            ("Dance Competition Registration", "Verify choreography team rosters, music tracks, and time slots."),
            ("Singing Competition Registration", "Confirm solo and band entries, accompaniment cues, and judging sheets."),
            ("Performance Rehearsal", "Conduct full technical walk-throughs and stage blocking for finalists."),
            ("Cultural Program Finalization", "Lock the master cue sheet, emcee script, and evening performance sequence."),
        ],
        "Marketing & Publicity": [
            ("Festival Poster Design", "Finalize official Vibrance 2026 visual identity and print artwork."),
            ("Social Media Campaign", "Launch countdown reels, artist reveals, and campus-wide digital promotions."),
            ("College Invitation Distribution", "Dispatch formal invites and brochures to partner colleges across the city."),
            ("Promotional Video Release", "Publish the official festival aftermovie teaser and schedule trailer."),
        ],
        "Hospitality": [
            ("Guest Invitation Confirmation", "Confirm RSVPs, travel itineraries, and keynote arrival timings."),
            ("Guest Accommodation Arrangement", "Assign campus guest house rooms, welcome kits, and transport shuttles."),
            ("Refreshment Counter Preparation", "Stock performer hydration stations and VIP hospitality lounge catering."),
            ("VIP Reception Arrangement", "Brief student ushers and set up the ceremonial welcome desk."),
        ],
        "Security & Logistics": [
            ("Security Personnel Allocation", "Brief campus marshals and assign perimeter, stage, and gate posts."),
            ("Entry Gate Arrangement", "Erect barricades, bag-check lanes, and digital pass scanning kiosks."),
            ("Crowd Management Planning", "Map peak-hour footfall corridors, holding zones, and queue stewards."),
            ("Emergency Exit Inspection", "Audit unobstructed egress routes, fire extinguishers, and first-aid posts."),
        ],
        "Technical & IT": [
            ("Registration Portal Setup", "Deploy the online participant registration portal and event categories."),
            ("Online Registration Testing", "Verify form validation, confirmation emails, and concurrent load handling."),
            ("QR Code Pass Generation", "Generate encrypted digital entry passes linked to verified participants."),
            ("Live Display System Setup", "Configure stage LED walls, live schedule tickers, and lobby info screens."),
        ],
    }

    act_ids = {}
    for dept_name, acts in activities_seed.items():
        d_id = dept_ids[dept_name]
        for act_name, act_desc in acts:
            cursor.execute(
                """
                INSERT INTO Activities (activity_name, department_id, description)
                VALUES (?, ?, ?)
                """,
                (act_name, d_id, act_desc),
            )
            act_ids[act_name] = cursor.lastrowid

    dependencies_seed = [
        ("Stage Framework Installation", "Main Stage Decoration"),
        ("Main Stage Decoration", "Backdrop and Banner Installation"),
        ("Stage Framework Installation", "Green Room Preparation"),
        ("Main Stage Decoration", "Audio System Installation"),
        ("Backdrop and Banner Installation", "Stage Lighting Setup"),
        ("Audio System Installation", "Microphone Configuration"),
        ("Microphone Configuration", "Final Sound Check"),
        ("Stage Lighting Setup", "Final Sound Check"),
        ("Festival Poster Design", "Social Media Campaign"),
        ("Festival Poster Design", "College Invitation Distribution"),
        ("Social Media Campaign", "Promotional Video Release"),
        ("Festival Poster Design", "Registration Portal Setup"),
        ("College Invitation Distribution", "Guest Invitation Confirmation"),
        ("Registration Portal Setup", "Online Registration Testing"),
        ("Online Registration Testing", "QR Code Pass Generation"),
        ("Live Display System Setup", "Final Sound Check"),
        ("Registration Portal Setup", "Dance Competition Registration"),
        ("Registration Portal Setup", "Singing Competition Registration"),
        ("QR Code Pass Generation", "Entry Gate Arrangement"),
        ("Final Sound Check", "Performance Rehearsal"),
        ("Dance Competition Registration", "Performance Rehearsal"),
        ("Singing Competition Registration", "Performance Rehearsal"),
        ("Performance Rehearsal", "Cultural Program Finalization"),
        ("Guest Invitation Confirmation", "Guest Accommodation Arrangement"),
        ("Guest Invitation Confirmation", "VIP Reception Arrangement"),
        ("Guest Accommodation Arrangement", "Refreshment Counter Preparation"),
        ("Security Personnel Allocation", "Entry Gate Arrangement"),
        ("Entry Gate Arrangement", "Crowd Management Planning"),
        ("Crowd Management Planning", "Emergency Exit Inspection"),
    ]

    for prereq_name, dep_name in dependencies_seed:
        cursor.execute(
            """
            INSERT INTO Dependencies (prerequisite_activity_id, dependent_activity_id)
            VALUES (?, ?)
            """,
            (act_ids[prereq_name], act_ids[dep_name]),
        )

    return act_ids


def load_sample_festival_preset(db_path: str = DB_PATH) -> None:
    """Restore clean valid sample festival departments, activities, and DAG dependencies."""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Dependencies")
        cursor.execute("DELETE FROM Activities")
        cursor.execute("DELETE FROM Departments")
        seed_initial_data(cursor)
        conn.commit()
    finally:
        conn.close()


def load_impossible_example_preset(db_path: str = DB_PATH) -> None:
    """
    Load a realistic festival dataset with a group-level department cycle:
    Stage Management -> Sound & Lighting (Main Stage Decoration -> Audio System Installation)
    AND Sound & Lighting -> Stage Management (Final Sound Check -> Green Room Preparation).
    Individual tasks form no cycle, yet departments form a cycle and cannot stay in uninterrupted blocks.
    """
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Dependencies")
        cursor.execute("DELETE FROM Activities")
        cursor.execute("DELETE FROM Departments")
        act_ids = seed_initial_data(cursor)

        # Add cross-department reverse constraint creating Stage Management <-> Sound & Lighting group cycle
        cursor.execute(
            """
            INSERT INTO Dependencies (prerequisite_activity_id, dependent_activity_id)
            VALUES (?, ?)
            """,
            (act_ids["Final Sound Check"], act_ids["Green Room Preparation"]),
        )
        conn.commit()
    finally:
        conn.close()


def current_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
