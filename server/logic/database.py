import sqlite3
import os
import sys
import time
import json
import threading
from datetime import datetime


def _get_shared_path():
    if hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    current = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(current, "..", ".."))
    return os.path.join(root, "shared")


sys.path.insert(0, _get_shared_path())

try:
    from config import DB_FILENAME
except ImportError:
    DB_FILENAME = "results.db"


def _get_db_path():
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), DB_FILENAME)
    current = os.path.dirname(os.path.abspath(__file__))
    root = os.path.abspath(os.path.join(current, "..", ".."))
    return os.path.join(root, DB_FILENAME)


DB_PATH = _get_db_path()


class Database:

    def __init__(self, db_path=None):
        self.db_path = db_path or DB_PATH
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.db_path, timeout=15.0, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        try:
            self.conn.execute("PRAGMA journal_mode = WAL")
            self.conn.execute("PRAGMA synchronous = NORMAL")
            self.conn.execute("PRAGMA busy_timeout = 5000")
        except Exception:
            pass
        self._create_tables()
        self._migrate()

    def _create_tables(self):
        cur = self.conn.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS quiz_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                station_id TEXT,
                station_name TEXT,
                station_ids TEXT,
                question_count INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                stopped INTEGER DEFAULT 0
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                fio TEXT NOT NULL,
                group_name TEXT NOT NULL,
                station_id TEXT,
                station_name TEXT,
                status TEXT DEFAULT 'waiting',
                question_count INTEGER DEFAULT 0,
                correct_count INTEGER DEFAULT 0,
                score REAL DEFAULT 0,
                percent REAL DEFAULT 0,
                grade INTEGER DEFAULT 0,
                started_at TEXT,
                finished_at TEXT,
                duration INTEGER DEFAULT 0,
                last_heartbeat REAL DEFAULT 0,
                FOREIGN KEY (quiz_id) REFERENCES quiz_sessions(id)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fio TEXT NOT NULL,
                group_name TEXT NOT NULL,
                station_id TEXT,
                station_name TEXT,
                score REAL,
                percent REAL,
                correct_count INTEGER,
                question_count INTEGER,
                grade INTEGER,
                duration INTEGER,
                finished_at TEXT
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS connected_students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fio TEXT NOT NULL,
                group_name TEXT NOT NULL,
                ip TEXT,
                connected_at TEXT NOT NULL,
                last_heartbeat REAL DEFAULT 0
            )
        """)

        cur.execute("CREATE INDEX IF NOT EXISTS idx_students_quiz ON students(quiz_id, status)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_connected_heartbeat ON connected_students(last_heartbeat)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_attempts_fio ON attempts(fio, group_name)")

        self.conn.commit()

    def _migrate(self):
        cur = self.conn.cursor()
        cur.execute("PRAGMA table_info(quiz_sessions)")
        columns = [row[1] for row in cur.fetchall()]

        if "station_ids" not in columns:
            try:
                cur.execute("ALTER TABLE quiz_sessions ADD COLUMN station_ids TEXT")
                self.conn.commit()
            except Exception:
                pass

    # ---------- Контроль ----------

    def create_quiz(self, topic, station_id=None, station_name=None,
                    question_count=7, station_ids=None):
        with self._lock:
            cur = self.conn.cursor()
            station_ids_json = json.dumps(station_ids or [], ensure_ascii=False)
            cur.execute("""
                INSERT INTO quiz_sessions
                (topic, station_id, station_name, station_ids,
                 question_count, started_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                topic, station_id, station_name, station_ids_json,
                question_count,
                datetime.now().isoformat(timespec="seconds"),
            ))
            self.conn.commit()
            return cur.lastrowid

    def get_active_quiz(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM quiz_sessions
                WHERE stopped = 0
                ORDER BY id DESC
                LIMIT 1
            """)
            row = cur.fetchone()
            if not row:
                return None
            data = dict(row)
            try:
                data["station_ids"] = json.loads(data.get("station_ids") or "[]")
            except Exception:
                data["station_ids"] = []
            return data

    def stop_quiz(self, quiz_id):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE quiz_sessions SET stopped = 1 WHERE id = ?",
                (quiz_id,)
            )
            cur.execute("""
                UPDATE students SET status = 'interrupted'
                WHERE quiz_id = ? AND status IN ('waiting', 'in_progress')
            """, (quiz_id,))
            self.conn.commit()

    def stop_all_active_quizzes(self):
        """Останавливает все незавершённые сессии контроля (при запуске или закрытии сервера)."""
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT id FROM quiz_sessions WHERE stopped = 0")
            active_ids = [row["id"] for row in cur.fetchall()]
            if not active_ids:
                return 0
            cur.execute("UPDATE quiz_sessions SET stopped = 1 WHERE stopped = 0")
            cur.execute("""
                UPDATE students SET status = 'interrupted'
                WHERE status IN ('waiting', 'in_progress')
                  AND quiz_id IN (SELECT id FROM quiz_sessions WHERE stopped = 1)
            """)
            self.conn.commit()
            return len(active_ids)

    # ---------- Студенты ----------

    def add_student(self, quiz_id, fio, group_name):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO students
                (quiz_id, fio, group_name, status, last_heartbeat)
                VALUES (?, ?, ?, 'waiting', ?)
            """, (quiz_id, fio, group_name, time.time()))
            self.conn.commit()
            return cur.lastrowid

    def find_student(self, quiz_id, fio, group_name):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM students
                WHERE quiz_id = ? AND fio = ? AND group_name = ?
                ORDER BY id DESC LIMIT 1
            """, (quiz_id, fio, group_name))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_student_by_id(self, student_id):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM students WHERE id = ?", (student_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    def update_student_start(self, student_id, station_id, station_name, question_count):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                UPDATE students
                SET station_id = ?, station_name = ?, status = 'in_progress',
                    question_count = ?, started_at = ?, last_heartbeat = ?
                WHERE id = ?
            """, (
                station_id, station_name, question_count,
                datetime.now().isoformat(timespec="seconds"),
                time.time(), student_id,
            ))
            self.conn.commit()

    def update_student_finish(self, student_id, correct_count, score, percent, grade, duration):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                UPDATE students
                SET status = 'finished', correct_count = ?, score = ?,
                    percent = ?, grade = ?, duration = ?, finished_at = ?
                WHERE id = ?
            """, (
                correct_count, score, percent, grade, duration,
                datetime.now().isoformat(timespec="seconds"),
                student_id,
            ))
            self.conn.commit()

    def update_heartbeat(self, student_id):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "UPDATE students SET last_heartbeat = ? WHERE id = ?",
                (time.time(), student_id)
            )
            self.conn.commit()

    def get_all_students(self, quiz_id):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM students WHERE quiz_id = ?
                ORDER BY id
            """, (quiz_id,))
            return [dict(row) for row in cur.fetchall()]

    def check_timeouts(self, quiz_id, timeout_seconds):
        with self._lock:
            now = time.time()
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM students
                WHERE quiz_id = ? AND status IN ('waiting', 'in_progress')
            """, (quiz_id,))
            students = [dict(r) for r in cur.fetchall()]

            for s in students:
                last = s.get("last_heartbeat") or 0
                if now - last > timeout_seconds:
                    cur.execute(
                        "UPDATE students SET status = 'interrupted' WHERE id = ?",
                        (s["id"],)
                    )
            self.conn.commit()

    # ---------- Подключённые ----------

    def register_connection(self, fio, group_name, ip=""):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM connected_students
                WHERE fio = ? AND group_name = ?
                ORDER BY id DESC LIMIT 1
            """, (fio, group_name))
            row = cur.fetchone()

            now = time.time()
            if row:
                cur.execute("""
                    UPDATE connected_students
                    SET last_heartbeat = ?, ip = ?
                    WHERE id = ?
                """, (now, ip, row["id"]))
                self.conn.commit()
                return row["id"]
            else:
                cur.execute("""
                    INSERT INTO connected_students
                    (fio, group_name, ip, connected_at, last_heartbeat)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    fio, group_name, ip,
                    datetime.now().isoformat(timespec="seconds"),
                    now,
                ))
                self.conn.commit()
                return cur.lastrowid

    def get_connected_students(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM connected_students
                ORDER BY id
            """)
            return [dict(row) for row in cur.fetchall()]

    def cleanup_connections(self, timeout_seconds):
        with self._lock:
            now = time.time()
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM connected_students")
            rows = [dict(r) for r in cur.fetchall()]
            for r in rows:
                last = r.get("last_heartbeat") or 0
                if now - last > timeout_seconds:
                    cur.execute(
                        "DELETE FROM connected_students WHERE id = ?",
                        (r["id"],)
                    )
            self.conn.commit()

    def remove_connection(self, fio, group_name):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                DELETE FROM connected_students
                WHERE fio = ? AND group_name = ?
            """, (fio, group_name))
            self.conn.commit()

    def clear_connections(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM connected_students")
            self.conn.commit()

    # ---------- История ----------

    def save_attempt(self, fio, group_name, station_id, station_name,
                     score, percent, correct_count, question_count,
                     grade, duration):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                INSERT INTO attempts
                (fio, group_name, station_id, station_name, score, percent,
                 correct_count, question_count, grade, duration, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                fio, group_name, station_id, station_name,
                score, percent, correct_count, question_count,
                grade, duration,
                datetime.now().isoformat(timespec="seconds"),
            ))
            self.conn.commit()

    def get_student_history(self, fio, group_name):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("""
                SELECT * FROM attempts
                WHERE fio = ? AND group_name = ?
                ORDER BY id DESC
            """, (fio, group_name))
            return [dict(r) for r in cur.fetchall()]

    def get_all_attempts(self):
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM attempts ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]

    def close(self):
        with self._lock:
            try:
                self.conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    db = Database()
    print(f"База данных создана: {db.db_path}")
    print("Таблицы:")
    cur = db.conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    for row in cur.fetchall():
        print(f"  - {row[0]}")
    db.close()
