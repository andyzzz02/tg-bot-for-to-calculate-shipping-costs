import sqlite3
import json
from datetime import datetime
from threading import RLock
from contextlib import contextmanager

from config import USERS_DB_FILE


class Database:
    def __init__(self, db_path=USERS_DB_FILE):
        self.db_path = db_path
        self._lock = RLock()
        self._init_db()

    @contextmanager
    def connection(self):
        with self._lock:
            conn = sqlite3.connect(self.db_path, timeout=10)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_db(self):
        with self.connection() as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    first_seen TEXT,
                    last_seen TEXT,
                    blocked INTEGER DEFAULT 0,
                    blocked_at TEXT
                )
            ''')
            conn.execute('''
                CREATE TABLE IF NOT EXISTS user_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    action TEXT,
                    count INTEGER DEFAULT 1,
                    updated_at TEXT,
                    UNIQUE(user_id, action)
                )
            ''')
            conn.execute('''
                CREATE TABLE IF NOT EXISTS promo_usage (
                    code TEXT,
                    user_id INTEGER,
                    username TEXT,
                    used_at TEXT,
                    PRIMARY KEY (code, user_id)
                )
            ''')
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_user_actions_user_id ON user_actions(user_id)
            ''')
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_promo_usage_code ON promo_usage(code)
            ''')

    def track_user(self, user_id: int, username: str, first_name: str, action: str):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self.connection() as conn:
            # Обновляем или вставляем пользователя
            conn.execute('''
                INSERT INTO users (id, username, first_name, first_seen, last_seen)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name,
                    last_seen = excluded.last_seen
            ''', (user_id, username or "", first_name or "", now_str, now_str))

            # Обновляем счетчик действий
            conn.execute('''
                INSERT INTO user_actions (user_id, action, count, updated_at)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(user_id, action) DO UPDATE SET
                    count = count + 1,
                    updated_at = excluded.updated_at
            ''', (user_id, action, now_str))

    def get_user_actions(self, user_id: int) -> dict:
        with self.connection() as conn:
            rows = conn.execute('SELECT action, count FROM user_actions WHERE user_id = ?', (user_id,)).fetchall()
            return {row['action']: row['count'] for row in rows}

    def get_all_users(self) -> list:
        with self.connection() as conn:
            rows = conn.execute('''
                SELECT u.*, GROUP_CONCAT(ua.action || ':' || ua.count) as actions
                FROM users u
                LEFT JOIN user_actions ua ON u.id = ua.user_id
                GROUP BY u.id
                ORDER BY u.last_seen DESC
            ''').fetchall()
            result = []
            for row in rows:
                user = dict(row)
                user['actions'] = {}
                if row['actions']:
                    for item in row['actions'].split(','):
                        if ':' in item:
                            action, count = item.split(':', 1)
                            user['actions'][action] = int(count)
                result.append(user)
            return result

    def get_user_count(self) -> int:
        with self.connection() as conn:
            return conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]

    def mark_blocked(self, user_id: int):
        with self.connection() as conn:
            conn.execute('UPDATE users SET blocked = 1, blocked_at = ? WHERE id = ?',
                        (datetime.now().strftime("%Y-%m-%d %H:%M"), user_id))

    def get_active_users(self) -> list:
        with self.connection() as conn:
            return [row['id'] for row in conn.execute('SELECT id FROM users WHERE blocked = 0')]

    def track_promo_use(self, code: str, user_id: int, username: str):
        with self.connection() as conn:
            conn.execute('''
                INSERT INTO promo_usage (code, user_id, username, used_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(code, user_id) DO NOTHING
            ''', (code.upper(), user_id, username or "", datetime.now().strftime("%Y-%m-%d %H:%M")))

    def get_promo_stats(self, code: str = None) -> dict:
        with self.connection() as conn:
            if code:
                rows = conn.execute('''
                    SELECT user_id, username, used_at FROM promo_usage WHERE code = ?
                ''', (code.upper(),)).fetchall()
                users = {row['user_id']: row['username'] for row in rows}
                return {"uses": len(rows), "users": users}
            else:
                rows = conn.execute('''
                    SELECT code, COUNT(*) as uses, COUNT(DISTINCT user_id) as unique_users
                    FROM promo_usage GROUP BY code
                ''').fetchall()
                return {row['code']: {"uses": row['uses'], "unique_users": row['unique_users']} for row in rows}