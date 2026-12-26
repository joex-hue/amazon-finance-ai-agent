"""数据库访问封装层。"""

import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from database.seed import DEFAULT_DB_PATH, init_db


def get_db_path() -> Path:
    env_path = os.getenv("DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def ensure_database() -> Path:
    db_path = get_db_path()
    if not db_path.exists():
        init_db(db_path)
    return db_path


def query_all(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    db_path = ensure_database()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def execute_write(sql: str, params: tuple = ()) -> int:
    db_path = ensure_database()
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid or 0
    finally:
        conn.close()


def log_agent_audit(
    user_query: str,
    mode: str,
    tools_called: str,
    latency_ms: int,
    status: str = "SUCCESS",
) -> None:
    execute_write(
        """
        INSERT INTO agent_audit_logs (user_query, mode, tools_called, latency_ms, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_query, mode, tools_called, latency_ms, status),
    )


def get_recent_audit_logs(limit: int = 20) -> List[Dict[str, Any]]:
    return query_all(
        """
        SELECT id, user_query, mode, tools_called, latency_ms, status, created_at
        FROM agent_audit_logs
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
