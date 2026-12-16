from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """
    Hafif, thread-safe SQLite (WAL) veri deposu.
    Garaj araçları, çok turlu sohbet oturumları/mesajları ve ELM327 OBD taramalarını saklar.
    Repository metotları izole tutulduğu için ileride PostgreSQL'e geçiş kolaydır.
    """

    def __init__(self, db_path: str):
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if self.db_path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = self._connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._tx() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS vehicles (
                    id TEXT PRIMARY KEY,
                    nickname TEXT,
                    make TEXT NOT NULL,
                    model TEXT NOT NULL,
                    year INTEGER,
                    engine TEXT,
                    fuel_type TEXT,
                    transmission TEXT,
                    mileage_km INTEGER,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    vehicle_id TEXT REFERENCES vehicles(id) ON DELETE SET NULL,
                    active_make TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session_created
                    ON chat_messages(session_id, created_at);

                CREATE TABLE IF NOT EXISTS obd_scans (
                    id TEXT PRIMARY KEY,
                    vehicle_id TEXT REFERENCES vehicles(id) ON DELETE SET NULL,
                    codes_json TEXT NOT NULL,
                    live_pids_json TEXT,
                    emergency_level TEXT NOT NULL,
                    can_drive INTEGER,
                    fuel_mismatch INTEGER NOT NULL DEFAULT 0,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def ping(self) -> bool:
        try:
            with self._tx() as conn:
                conn.execute("SELECT 1;").fetchone()
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Garaj Araçları (Vehicles CRUD)
    # ------------------------------------------------------------------
    def create_vehicle(self, data: Dict[str, Any]) -> Dict[str, Any]:
        vid = str(uuid.uuid4())
        now = _utc_now()
        with self._tx() as conn:
            conn.execute(
                """
                INSERT INTO vehicles (
                    id, nickname, make, model, year, engine, fuel_type,
                    transmission, mileage_km, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid,
                    data.get("nickname"),
                    data["make"],
                    data["model"],
                    data.get("year"),
                    data.get("engine"),
                    data.get("fuel_type"),
                    data.get("transmission"),
                    data.get("mileage_km"),
                    data.get("notes"),
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vid,)).fetchone()
            return dict(row)

    def list_vehicles(self) -> List[Dict[str, Any]]:
        with self._tx() as conn:
            rows = conn.execute(
                "SELECT * FROM vehicles ORDER BY updated_at DESC, created_at DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_vehicle(self, vehicle_id: str) -> Optional[Dict[str, Any]]:
        with self._tx() as conn:
            row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
            return dict(row) if row else None

    def update_vehicle(self, vehicle_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {
            "nickname", "make", "model", "year", "engine",
            "fuel_type", "transmission", "mileage_km", "notes",
        }
        updates = {k: v for k, v in patch.items() if k in allowed}
        if not updates:
            return self.get_vehicle(vehicle_id)
        updates["updated_at"] = _utc_now()
        cols = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [vehicle_id]
        with self._tx() as conn:
            cur = conn.execute(f"UPDATE vehicles SET {cols} WHERE id = ?", params)
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
            return dict(row) if row else None

    def delete_vehicle(self, vehicle_id: str) -> bool:
        with self._tx() as conn:
            cur = conn.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Sohbet Oturumları & Mesajlar (Sessions & Messages)
    # ------------------------------------------------------------------
    def create_session(
        self,
        title: str,
        vehicle_id: Optional[str] = None,
        active_make: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = str(uuid.uuid4())
        now = _utc_now()
        with self._tx() as conn:
            conn.execute(
                """
                INSERT INTO chat_sessions (id, title, vehicle_id, active_make, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sid, title[:120], vehicle_id, active_make, now, now),
            )
            row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (sid,)).fetchone()
            return dict(row)

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._tx() as conn:
            row = conn.execute("SELECT * FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
            return dict(row) if row else None

    def update_session_state(
        self,
        session_id: str,
        active_make: Optional[str] = None,
        vehicle_id: Optional[str] = None,
    ) -> None:
        now = _utc_now()
        with self._tx() as conn:
            if vehicle_id is not None:
                conn.execute(
                    "UPDATE chat_sessions SET active_make = ?, vehicle_id = ?, updated_at = ? WHERE id = ?",
                    (active_make, vehicle_id, now, session_id),
                )
            else:
                conn.execute(
                    "UPDATE chat_sessions SET active_make = ?, updated_at = ? WHERE id = ?",
                    (active_make, now, session_id),
                )

    def list_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._tx() as conn:
            rows = conn.execute(
                """
                SELECT s.*, COUNT(m.id) AS message_count
                FROM chat_sessions s
                LEFT JOIN chat_messages m ON m.session_id = s.id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_session(self, session_id: str) -> bool:
        with self._tx() as conn:
            cur = conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
            return cur.rowcount > 0

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        mid = str(uuid.uuid4())
        now = _utc_now()
        meta_str = json.dumps(metadata, ensure_ascii=False) if metadata is not None else None
        with self._tx() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (mid, session_id, role, content, meta_str, now),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
        return {
            "id": mid,
            "session_id": session_id,
            "role": role,
            "content": content,
            "metadata": metadata,
            "created_at": now,
        }

    def add_turn(
        self,
        session_id: str,
        user_content: str,
        assistant_content: str,
        user_metadata: Optional[Dict[str, Any]] = None,
        assistant_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Kullanıcı ve asistan mesajlarını tek atomik işlemde kaydeder (yarım user satırını önler)."""
        user_mid = str(uuid.uuid4())
        asst_mid = str(uuid.uuid4())
        now = _utc_now()
        user_meta_str = json.dumps(user_metadata, ensure_ascii=False) if user_metadata is not None else None
        asst_meta_str = json.dumps(assistant_metadata, ensure_ascii=False) if assistant_metadata is not None else None
        with self._tx() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, 'user', ?, ?, ?)
                """,
                (user_mid, session_id, user_content, user_meta_str, now),
            )
            conn.execute(
                """
                INSERT INTO chat_messages (id, session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, 'assistant', ?, ?, ?)
                """,
                (asst_mid, session_id, assistant_content, asst_meta_str, now),
            )
            conn.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
        return {
            "id": asst_mid,
            "user_message_id": user_mid,
            "session_id": session_id,
            "role": "assistant",
            "content": assistant_content,
            "metadata": assistant_metadata,
            "created_at": now,
        }

    def list_messages(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Oturumun en güncel `limit` mesajını kronolojik (eskiden yeniye) sırada döndürür."""
        return self.list_recent_messages(session_id, limit=limit)

    def list_recent_messages(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Uzun oturumlarda son `limit` mesajı kuyruktan (DESC) çekip kronolojik sıraya çevirir."""
        with self._tx() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, metadata_json, created_at
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY rowid DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
            rows.reverse()
            result = []
            for r in rows:
                item = dict(r)
                raw_meta = item.pop("metadata_json", None)
                item["metadata"] = json.loads(raw_meta) if raw_meta else None
                result.append(item)
            return result

    # ------------------------------------------------------------------
    # ELM327 / OBD-II Tarama Geçmişi (OBD Scans)
    # ------------------------------------------------------------------
    def create_obd_scan(
        self,
        codes: List[str],
        emergency_level: str,
        can_drive: Optional[bool],
        fuel_mismatch: bool,
        summary: Dict[str, Any],
        vehicle_id: Optional[str] = None,
        live_pids: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        scan_id = str(uuid.uuid4())
        now = _utc_now()
        with self._tx() as conn:
            conn.execute(
                """
                INSERT INTO obd_scans (
                    id, vehicle_id, codes_json, live_pids_json,
                    emergency_level, can_drive, fuel_mismatch, summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    vehicle_id,
                    json.dumps(codes, ensure_ascii=False),
                    json.dumps(live_pids, ensure_ascii=False) if live_pids else None,
                    emergency_level,
                    None if can_drive is None else (1 if can_drive else 0),
                    1 if fuel_mismatch else 0,
                    json.dumps(summary, ensure_ascii=False),
                    now,
                ),
            )
        return {
            "id": scan_id,
            "vehicle_id": vehicle_id,
            "codes": codes,
            "live_pids": live_pids,
            "emergency_level": emergency_level,
            "can_drive": can_drive,
            "fuel_mismatch": fuel_mismatch,
            "summary": summary,
            "created_at": now,
        }

    def list_obd_scans(self, vehicle_id: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
        with self._tx() as conn:
            if vehicle_id:
                rows = conn.execute(
                    "SELECT * FROM obd_scans WHERE vehicle_id = ? ORDER BY created_at DESC LIMIT ?",
                    (vehicle_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM obd_scans ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            scans = []
            for r in rows:
                d = dict(r)
                scans.append(
                    {
                        "id": d["id"],
                        "vehicle_id": d["vehicle_id"],
                        "codes": json.loads(d["codes_json"]),
                        "live_pids": json.loads(d["live_pids_json"]) if d["live_pids_json"] else None,
                        "emergency_level": d["emergency_level"],
                        "can_drive": None if d["can_drive"] is None else bool(d["can_drive"]),
                        "fuel_mismatch": bool(d["fuel_mismatch"]),
                        "summary": json.loads(d["summary_json"]),
                        "created_at": d["created_at"],
                    }
                )
            return scans
