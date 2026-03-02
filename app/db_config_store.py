"""本地 SQLite 存储数据库连接配置"""
import json
import sqlite3
from pathlib import Path
from typing import Optional
from app.config import CONFIG_DB_PATH


def _init_db():
    CONFIG_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(CONFIG_DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS db_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            db_type TEXT NOT NULL,
            host TEXT,
            port INTEGER,
            user TEXT,
            password TEXT,
            database TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def get_connection():
    _init_db()
    return sqlite3.connect(str(CONFIG_DB_PATH))


def list_configs() -> list[dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, name, db_type, host, port, user, password, database, created_at FROM db_configs ORDER BY id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_config(config_id: int) -> Optional[dict]:
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id, name, db_type, host, port, user, password, database FROM db_configs WHERE id = ?",
        (config_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def add_config(name: str, db_type: str, host: Optional[str], port: Optional[int],
               user: Optional[str], password: Optional[str], database: str) -> int:
    conn = get_connection()
    cur = conn.execute(
        """INSERT INTO db_configs (name, db_type, host, port, user, password, database)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (name, db_type, host, port, user, password, database),
    )
    conn.commit()
    pk = cur.lastrowid
    conn.close()
    return pk


def update_config(config_id: int, name: str, db_type: str, host: Optional[str], port: Optional[int],
                  user: Optional[str], password: Optional[str], database: str) -> bool:
    conn = get_connection()
    cur = conn.execute(
        """UPDATE db_configs SET name=?, db_type=?, host=?, port=?, user=?, password=?, database=?
           WHERE id=?""",
        (name, db_type, host, port, user, password, database, config_id),
    )
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return ok


def delete_config(config_id: int) -> bool:
    conn = get_connection()
    cur = conn.execute("DELETE FROM db_configs WHERE id = ?", (config_id,))
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return ok
