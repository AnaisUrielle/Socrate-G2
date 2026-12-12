"""Persistance SQLite du service `/chat` (tâche T2).

Deux tables :

- `sessions` : l'état d'une session (`SessionState` du contrat, sérialisé en JSON),
  pour qu'une conversation puisse reprendre après un redémarrage du service.
- `calls` : un enregistrement par appel modèle (modèle, latence, tokens, coût,
  succès ou erreur). C'est le journal lu par `session_cost` et par l'équipe C.

Un seul objet `SessionStore` ouvre une seule connexion, protégée par un verrou,
ce qui permet aussi d'utiliser une base `:memory:` dans les tests.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from typing import Optional

from pydantic import BaseModel

from contracts.models import ProviderResponse, SessionState

from .cost import Cost

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    state_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    created_at REAL NOT NULL,
    model TEXT NOT NULL,
    profile TEXT NOT NULL,
    latency_ms REAL NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cost_usd REAL NOT NULL,
    ok INTEGER NOT NULL,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_calls_session ON calls(session_id);
"""


class CallRecord(BaseModel):
    """Une ligne du journal des appels modèle."""

    session_id: Optional[str]
    created_at: float
    model: str
    profile: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    cost_usd: float
    ok: bool
    error: Optional[str] = None


class SessionStore:
    """Sessions et journal des appels, dans une base SQLite."""

    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def save_session(self, state: SessionState) -> None:
        """Crée la session ou remplace son état."""
        now = time.time()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO sessions (session_id, created_at, updated_at, state_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    state_json = excluded.state_json
                """,
                (state.session_id, now, now, state.model_dump_json()),
            )
            self._conn.commit()

    def get_session(self, session_id: str) -> Optional[SessionState]:
        """Renvoie l'état de la session, ou `None` si elle n'existe pas."""
        with self._lock:
            row = self._conn.execute(
                "SELECT state_json FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        return SessionState.model_validate_json(row["state_json"])

    # ------------------------------------------------------------------
    # Journal des appels et coût
    # ------------------------------------------------------------------

    def log_call(
        self,
        session_id: Optional[str],
        *,
        model: str,
        profile: str,
        latency_ms: float,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: float = 0.0,
        ok: bool = True,
        error: Optional[str] = None,
    ) -> None:
        """Enregistre un appel modèle, réussi ou non."""
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO calls (session_id, created_at, model, profile, latency_ms,
                                   input_tokens, output_tokens, cost_usd, ok, error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id, time.time(), model, profile, float(latency_ms),
                    int(input_tokens), int(output_tokens), float(cost_usd),
                    1 if ok else 0, error,
                ),
            )
            self._conn.commit()

    def log_response(self, session_id: Optional[str], response: ProviderResponse) -> None:
        """Enregistre un appel réussi à partir de la réponse du provider."""
        self.log_call(
            session_id,
            model=response.model,
            profile=response.profile,
            latency_ms=response.latency_ms,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost_usd=response.cost_usd,
            ok=True,
        )

    def list_calls(self, session_id: str) -> list[CallRecord]:
        """Appels d'une session, dans l'ordre chronologique."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM calls WHERE session_id = ? ORDER BY id", (session_id,)
            ).fetchall()
        return [
            CallRecord(
                session_id=r["session_id"], created_at=r["created_at"], model=r["model"],
                profile=r["profile"], latency_ms=r["latency_ms"],
                input_tokens=r["input_tokens"], output_tokens=r["output_tokens"],
                cost_usd=r["cost_usd"], ok=bool(r["ok"]), error=r["error"],
            )
            for r in rows
        ]

    def session_cost(self, session_id: str) -> Cost:
        """Coût cumulé de la session. Tout à zéro si la session n'a aucun appel."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN ok = 1 THEN 1 ELSE 0 END), 0) AS calls,
                    COALESCE(SUM(CASE WHEN ok = 0 THEN 1 ELSE 0 END), 0) AS failed,
                    COALESCE(SUM(input_tokens), 0) AS tokens_in,
                    COALESCE(SUM(output_tokens), 0) AS tokens_out,
                    COALESCE(SUM(cost_usd), 0.0) AS cost,
                    COALESCE(AVG(CASE WHEN ok = 1 THEN latency_ms END), 0.0) AS latency
                FROM calls WHERE session_id = ?
                """,
                (session_id,),
            ).fetchone()
        return Cost(
            session_id=session_id,
            calls=row["calls"],
            failed_calls=row["failed"],
            input_tokens=row["tokens_in"],
            output_tokens=row["tokens_out"],
            cost_usd=row["cost"],
            avg_latency_ms=row["latency"],
        )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
