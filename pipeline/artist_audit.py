"""Возобновляемая сверка кредитов Discogs без записи в базу каталога."""

import json
import logging
import sqlite3
import time
from pathlib import Path

from .discogs import Discogs, DiscogsAuthError
from .match import primary_artist_names

log = logging.getLogger(__name__)


def run(conn, discogs: Discogs, output: Path, budget_minutes: float | None = None) -> dict:
    deadline = None if budget_minutes is None else time.monotonic() + 60 * budget_minutes
    with conn.transaction():
        conn.execute("set transaction read only")
        snapshot = conn.execute(
            """select id, artist_display from master
               order by (artist_display ~* '(, | & | / | and | featuring | feat[.])') desc, id"""
        ).fetchall()

    with sqlite3.connect(output) as audit:
        audit.execute("""create table if not exists credits (
            id integer primary key, previous_display text not null,
            status text not null, primary_names text
        )""")
        completed = {row[0]: row[1:] for row in audit.execute("select id, status, primary_names from credits")}
        totals = dict.fromkeys(("verified", "multiple", "missing", "errors", "pending"), 0)
        for album in snapshot:
            master_id = album["id"]
            cached = completed.get(master_id)
            if cached:
                status, names_json = cached
                _count(totals, status, json.loads(names_json) if names_json else [])
                continue
            if deadline is not None and time.monotonic() >= deadline:
                totals["pending"] += 1
                continue
            try:
                data = discogs.master(master_id) if master_id > 0 else discogs.release(-master_id)
            except DiscogsAuthError:
                raise
            except (RuntimeError, ValueError, OSError):
                log.exception("Не удалось проверить кредиты %s", master_id)
                totals["errors"] += 1
                totals["pending"] += 1
                continue
            names = primary_artist_names(data.get("artists") or []) if data else []
            status = "verified" if names else "missing"
            audit.execute("insert or ignore into credits values (?, ?, ?, ?)",
                          (master_id, album["artist_display"], status, json.dumps(names, ensure_ascii=False)))
            audit.commit()
            _count(totals, status, names)
        return {"total": len(snapshot), **totals}


def _count(totals: dict, status: str, names: list[str]) -> None:
    totals[status] += 1
    totals["multiple"] += len(set(names)) > 1
