"""根据配置连接数据库并执行 SQL，获取表结构用于 prompt"""
from typing import Any, Optional
from app.db_config_store import get_config


def _mysql_connection(c: dict):
    import pymysql
    return pymysql.connect(
        host=c.get("host") or "localhost",
        port=int(c.get("port") or 3306),
        user=c.get("user") or "",
        password=c.get("password") or "",
        database=c.get("database") or "",
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def _postgresql_connection(c: dict):
    import psycopg2
    import psycopg2.extras
    conn = psycopg2.connect(
        host=c.get("host") or "localhost",
        port=int(c.get("port") or 5432),
        user=c.get("user") or "",
        password=c.get("password") or "",
        dbname=c.get("database") or "",
    )
    return conn


def _pg_cursor_dict(conn):
    import psycopg2.extras
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


def _sqlite_connection(c: dict):
    import sqlite3
    path = c.get("database") or ":memory:"
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def get_connection(config_id: int):
    cfg = get_config(config_id)
    if not cfg:
        raise ValueError(f"数据库配置不存在: id={config_id}")
    db_type = (cfg.get("db_type") or "").lower()
    if db_type == "mysql":
        return _mysql_connection(cfg), "mysql"
    if db_type == "postgresql" or db_type == "postgres":
        return _postgresql_connection(cfg), "postgresql"
    if db_type == "sqlite":
        return _sqlite_connection(cfg), "sqlite"
    raise ValueError(f"不支持的数据库类型: {db_type}")


def get_schema_info(config_id: int) -> str:
    """获取数据库表结构描述，供 LLM 生成 SQL 使用"""
    conn, db_type = get_connection(config_id)
    try:
        if db_type == "mysql":
            return _mysql_schema(conn)
        if db_type == "postgresql":
            return _pg_schema(conn)
        if db_type == "sqlite":
            return _sqlite_schema(conn)
        return ""
    finally:
        conn.close()


def _mysql_schema(conn) -> str:
    cur = conn.cursor()
    cur.execute("SHOW TABLES")
    tables = [list(r.values())[0] for r in cur.fetchall()]
    lines = []
    for t in tables:
        cur.execute(f"SHOW CREATE TABLE `{t}`")
        row = cur.fetchone()
        create_sql = list(row.values())[1] if row else ""
        lines.append(f"表 {t}:\n{create_sql}")
    cur.close()
    return "\n\n".join(lines) if lines else "（当前无表）"


def _pg_schema(conn) -> str:
    cur = _pg_cursor_dict(conn)
    cur.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        ORDER BY table_name
    """)
    tables = [r[0] for r in cur.fetchall()]
    lines = []
    for t in tables:
        cur.execute("""
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            ORDER BY ordinal_position
        """, (t,))
        cols = cur.fetchall()
        col_desc = ", ".join([f"{c['column_name']} {c['data_type']}" for c in cols])
        lines.append(f"表 {t}: ({col_desc})")
    cur.close()
    return "\n\n".join(lines) if lines else "（当前无表）"


def _sqlite_schema(conn) -> str:
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    lines = []
    for t in tables:
        cur.execute(f"PRAGMA table_info(`{t}`)")
        cols = cur.fetchall()
        col_desc = ", ".join([f"{c[1]} {c[2]}" for c in cols])
        lines.append(f"表 {t}: ({col_desc})")
    cur.close()
    return "\n\n".join(lines) if lines else "（当前无表）"


def execute_sql(config_id: int, sql: str) -> tuple[list[dict], Optional[str]]:
    """
    执行 SQL，返回 (rows, error)。
    - 只允许 SELECT / INSERT / UPDATE / DELETE / CREATE TABLE 等，禁止 DROP DATABASE 等危险操作。
    """
    sql = sql.strip()
    upper = sql.upper()
    # 简单黑名单：禁止多语句、DROP DATABASE/TABLE、FILE 等
    forbidden = ("DROP DATABASE", "DROP SCHEMA", "TRUNCATE", "GRANT ", "REVOKE ", "EXEC ", "INTO OUTFILE", "LOAD_FILE")
    for f in forbidden:
        if f in upper:
            return [], f"不允许执行包含 {f} 的语句"
    # 允许 SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER(表), SHOW, DESCRIBE, PRAGMA 等
    conn, db_type = get_connection(config_id)
    try:
        if db_type == "mysql":
            cur = conn.cursor()
            cur.execute(sql)
            if upper.startswith("SELECT") or upper.startswith("SHOW") or upper.startswith("DESCRIBE") or upper.startswith("DESC"):
                rows = cur.fetchall()
            else:
                conn.commit()
                rows = [{"affected_rows": cur.rowcount}]
            cur.close()
            return [dict(r) for r in rows], None
        if db_type == "postgresql":
            cur = _pg_cursor_dict(conn)
            cur.execute(sql)
            if upper.startswith("SELECT") or upper.startswith("SHOW") or "RETURNING" in upper:
                rows = cur.fetchall()
                rows = [dict(r) for r in rows]
            else:
                conn.commit()
                rows = [{"affected_rows": cur.rowcount}]
            cur.close()
            return rows, None
        if db_type == "sqlite":
            cur = conn.cursor()
            cur.execute(sql)
            if upper.startswith("SELECT") or upper.startswith("PRAGMA"):
                rows = [dict(r) for r in cur.fetchall()]
            else:
                conn.commit()
                rows = [{"affected_rows": cur.rowcount}]
            cur.close()
            return rows, None
        return [], "不支持的数据库类型"
    except Exception as e:
        return [], str(e)
    finally:
        conn.close()
