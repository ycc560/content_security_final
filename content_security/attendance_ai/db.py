import sqlite3
from config import DB_PATH


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            class_name TEXT,
            photo_path TEXT,
            embedding TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            activity_name TEXT NOT NULL,
            student_id TEXT NOT NULL,
            name TEXT NOT NULL,
            recognized_time TEXT NOT NULL,
            image_path TEXT,
            crop_path TEXT,
            face_box TEXT,
            emotion TEXT,
            confidence REAL
        );

        CREATE TABLE IF NOT EXISTS emotion_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_type TEXT NOT NULL,
            student_id TEXT,
            name TEXT,
            emotion TEXT NOT NULL,
            emotion_score REAL,
            recognized_time TEXT NOT NULL,
            image_path TEXT
        );

        CREATE TABLE IF NOT EXISTS attendance_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT,
            name TEXT,
            attendance_time TEXT NOT NULL,
            status TEXT NOT NULL,
            emotion TEXT,
            liveness_check TEXT NOT NULL,
            is_live INTEGER NOT NULL DEFAULT 1,
            image_path TEXT,
            match_confidence REAL
        );
        """
    )

    conn.commit()
    conn.close()
