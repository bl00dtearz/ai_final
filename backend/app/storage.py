"""SQLite persistence: one row per game (state as JSON) and one row per dialogue turn."""
import json
import sqlite3
import time
from contextlib import closing

from .config import get_settings
from .game import GameState

_SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id TEXT PRIMARY KEY,
    state_json TEXT NOT NULL,
    cost_usd REAL NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id TEXT NOT NULL REFERENCES games(id),
    suspect_id TEXT NOT NULL,
    kind TEXT NOT NULL,            -- 'ask' or 'present'
    player_text TEXT NOT NULL,     -- the question, or the evidence id
    reply TEXT NOT NULL,
    claims_json TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS turns_by_suspect ON turns(game_id, suspect_id, id);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_settings().db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    # migration for databases created before the judge: per-turn extra data (JSON)
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(turns)")}
    if "extra_json" not in cols:
        conn.execute("ALTER TABLE turns ADD COLUMN extra_json TEXT NOT NULL DEFAULT '{}'")
        conn.commit()
    # migration for the city map: which player a game belongs to
    gcols = {r["name"] for r in conn.execute("PRAGMA table_info(games)")}
    if "player_id" not in gcols:
        conn.execute("ALTER TABLE games ADD COLUMN player_id TEXT")
        conn.commit()
    return conn


def save_game(state: GameState) -> None:
    now = time.time()
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO games (id, state_json, cost_usd, player_id, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET state_json=excluded.state_json, "
            "cost_usd=excluded.cost_usd, updated_at=excluded.updated_at",
            (state.id, state.model_dump_json(), state.cost_usd, state.player_id, now, now))


def load_game(game_id: str) -> GameState | None:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT state_json FROM games WHERE id=?", (game_id,)).fetchone()
    return GameState.model_validate_json(row["state_json"]) if row else None


def add_turn(game_id: str, suspect_id: str, kind: str, player_text: str,
             reply: str, claims: list[str], extra: dict | None = None) -> None:
    """`extra`: judge result and caught contradiction for this turn (shown in the log)."""
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO turns (game_id, suspect_id, kind, player_text, reply, claims_json, extra_json, "
            "created_at) VALUES (?,?,?,?,?,?,?,?)",
            (game_id, suspect_id, kind, player_text, reply, json.dumps(claims),
             json.dumps(extra or {}, ensure_ascii=False), time.time()))


def get_turns(game_id: str, suspect_id: str | None = None, limit: int | None = None) -> list[dict]:
    """Turns oldest-first. With `limit`, returns the last `limit` turns."""
    sql = "SELECT suspect_id, kind, player_text, reply, claims_json, extra_json FROM turns WHERE game_id=?"
    args: list = [game_id]
    if suspect_id:
        sql += " AND suspect_id=?"
        args.append(suspect_id)
    sql += " ORDER BY id DESC"
    if limit:
        sql += " LIMIT ?"
        args.append(limit)
    with closing(_connect()) as conn:
        rows = conn.execute(sql, args).fetchall()
    return [{"suspect_id": r["suspect_id"], "kind": r["kind"], "player_text": r["player_text"],
             "reply": r["reply"], "claims": json.loads(r["claims_json"]),
             "extra": json.loads(r["extra_json"] or "{}")} for r in reversed(rows)]


def list_games(player_id: str) -> list[GameState]:
    """All games of one (anonymous) player, oldest first."""
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT state_json FROM games WHERE player_id=? ORDER BY created_at",
                            (player_id,)).fetchall()
    return [GameState.model_validate_json(r["state_json"]) for r in rows]
