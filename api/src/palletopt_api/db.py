"""SQLite persistence for `palletopt_api` (design spec §7).

Each request opens and closes its own `sqlite3.Connection` via `connect()`;
writes run inside an explicit transaction (`with conn:` commits on success,
rolls back on exception).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from os import PathLike

SCHEMA_VERSION = 1

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    unit_system TEXT NOT NULL,
    inputs_json TEXT NOT NULL,
    selected_solution_key TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS custom_pallets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    length_mm REAL NOT NULL,
    width_mm REAL NOT NULL,
    height_mm REAL NOT NULL,
    weight_kg REAL NOT NULL,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS custom_cases (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    inside_l REAL NOT NULL,
    inside_w REAL NOT NULL,
    inside_h REAL NOT NULL,
    spec_json TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS custom_vehicles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS project_vehicle (
    project_id TEXT PRIMARY KEY,
    vehicle_json TEXT NOT NULL,
    gap_mm REAL NOT NULL,
    allow_rotation INTEGER NOT NULL,
    rank_by_vehicle INTEGER NOT NULL
);
"""


def init_db(db_path: str | PathLike[str]) -> None:
    """Create tables (idempotent) and seed the single `schema_version` row."""
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(_SCHEMA_SQL)
        (count,) = conn.execute("SELECT COUNT(*) FROM schema_version").fetchone()
        if count == 0:
            conn.execute("INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))
        conn.commit()
    finally:
        conn.close()


@contextmanager
def connect(db_path: str | PathLike[str]) -> Iterator[sqlite3.Connection]:
    """Yield a fresh connection for one request; always closed afterward."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


# --- custom pallets ---------------------------------------------------------


def insert_custom_pallet(conn: sqlite3.Connection, row: dict) -> None:
    with conn:
        conn.execute(
            "INSERT INTO custom_pallets (id, name, length_mm, width_mm, height_mm, weight_kg, created_at) "
            "VALUES (:id, :name, :length_mm, :width_mm, :height_mm, :weight_kg, :created_at)",
            row,
        )


def list_custom_pallets(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, length_mm, width_mm, height_mm, weight_kg, created_at "
        "FROM custom_pallets ORDER BY created_at ASC"
    ).fetchall()


def delete_custom_pallet(conn: sqlite3.Connection, pallet_id: str) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM custom_pallets WHERE id = ?", (pallet_id,))
    return cur.rowcount > 0


# --- projects ----------------------------------------------------------------


def upsert_project_vehicle(conn: sqlite3.Connection, project_id: str, vehicle_load_json: str | None) -> None:
    """Write or delete the `project_vehicle` row for `project_id`. Must
    run inside the *same* `with conn:` transaction as the project row's
    own write (see `insert_project`/`update_project` below), so a failure
    here rolls back the project write too, and a failure in the project
    write never reaches here -- neither table is left with an orphan row
    (task A3 brief). A `None` `vehicle_load_json` deletes the row.
    """
    if vehicle_load_json is None:
        conn.execute("DELETE FROM project_vehicle WHERE project_id = ?", (project_id,))
    else:
        settings = json.loads(vehicle_load_json)
        conn.execute(
            "INSERT INTO project_vehicle "
            "(project_id, vehicle_json, gap_mm, allow_rotation, rank_by_vehicle) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(project_id) DO UPDATE SET vehicle_json = excluded.vehicle_json, "
            "gap_mm = excluded.gap_mm, allow_rotation = excluded.allow_rotation, "
            "rank_by_vehicle = excluded.rank_by_vehicle",
            (
                project_id,
                json.dumps(settings["vehicle"]),
                settings["gap_mm"],
                int(settings["allow_rotation"]),
                int(settings["rank_by_vehicle"]),
            ),
        )


def get_project_vehicle(conn: sqlite3.Connection, project_id: str) -> str | None:
    row = conn.execute("SELECT * FROM project_vehicle WHERE project_id = ?", (project_id,)).fetchone()
    if row is None:
        return None
    return json.dumps(
        {
            "vehicle": json.loads(row["vehicle_json"]),
            "gap_mm": row["gap_mm"],
            "allow_rotation": bool(row["allow_rotation"]),
            "rank_by_vehicle": bool(row["rank_by_vehicle"]),
        }
    )


def insert_project(conn: sqlite3.Connection, row: dict, vehicle_load_json: str | None = None) -> None:
    with conn:
        conn.execute(
            "INSERT INTO projects "
            "(id, name, unit_system, inputs_json, selected_solution_key, version, created_at, updated_at) "
            "VALUES (:id, :name, :unit_system, :inputs_json, :selected_solution_key, "
            ":version, :created_at, :updated_at)",
            row,
        )
        upsert_project_vehicle(conn, row["id"], vehicle_load_json)


def get_project(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()


def list_projects(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, updated_at FROM projects ORDER BY updated_at DESC, id DESC"
    ).fetchall()


def update_project(conn: sqlite3.Connection, row: dict, vehicle_load_json: str | None = None) -> int:
    """Atomic conditional write: `row` must include `id`, `expected_version`
    (the version the caller last saw), `updated_at`, and all other mutable
    columns. The version check and the increment happen in the single
    `UPDATE ... WHERE id = ? AND version = ?` statement below, so concurrent
    callers racing on the same stale version can never both succeed.

    Returns the number of rows updated: 1 on success, 0 if `id` doesn't
    exist or `expected_version` no longer matches the stored version (the
    caller must re-read the row on the same connection to tell those two
    cases apart and return 404 vs. 409). `project_vehicle` is only
    written when the project row itself updates, in the same transaction
    (task A3 brief); a stale/missing `id` leaves it untouched.
    """
    with conn:
        cur = conn.execute(
            "UPDATE projects SET name = :name, unit_system = :unit_system, "
            "inputs_json = :inputs_json, selected_solution_key = :selected_solution_key, "
            "version = version + 1, updated_at = :updated_at "
            "WHERE id = :id AND version = :expected_version",
            row,
        )
        if cur.rowcount:
            upsert_project_vehicle(conn, row["id"], vehicle_load_json)
    return cur.rowcount


def delete_project(conn: sqlite3.Connection, project_id: str) -> bool:
    with conn:
        conn.execute("DELETE FROM project_vehicle WHERE project_id = ?", (project_id,))
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return cur.rowcount > 0


# --- custom cases (case library, design spec §7) -----------------------------


def create_case(conn: sqlite3.Connection, row: dict) -> None:
    with conn:
        conn.execute(
            "INSERT INTO custom_cases "
            "(id, name, inside_l, inside_w, inside_h, spec_json, version, created_at, updated_at) "
            "VALUES (:id, :name, :inside_l, :inside_w, :inside_h, :spec_json, "
            ":version, :created_at, :updated_at)",
            row,
        )


def get_case(conn: sqlite3.Connection, case_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM custom_cases WHERE id = ?", (case_id,)).fetchone()


def list_cases(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM custom_cases ORDER BY name ASC, id ASC").fetchall()


def update_case(conn: sqlite3.Connection, row: dict) -> int:
    """Atomic conditional write, mirroring `update_project` above: the
    version check and the increment happen in one
    `UPDATE ... WHERE id = ? AND version = ?` statement, so concurrent
    callers racing on the same stale version can never both succeed.
    """
    with conn:
        cur = conn.execute(
            "UPDATE custom_cases SET name = :name, inside_l = :inside_l, inside_w = :inside_w, "
            "inside_h = :inside_h, spec_json = :spec_json, version = version + 1, "
            "updated_at = :updated_at "
            "WHERE id = :id AND version = :expected_version",
            row,
        )
    return cur.rowcount


def delete_case(conn: sqlite3.Connection, case_id: str) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM custom_cases WHERE id = ?", (case_id,))
    return cur.rowcount > 0


# --- custom vehicles (design spec §8, task A2) ------------------------------


def insert_custom_vehicle(conn: sqlite3.Connection, row: dict) -> None:
    with conn:
        conn.execute(
            "INSERT INTO custom_vehicles (id, name, spec_json, created_at) "
            "VALUES (:id, :name, :spec_json, :created_at)",
            row,
        )


def list_custom_vehicles(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT id, name, spec_json, created_at FROM custom_vehicles ORDER BY created_at ASC"
    ).fetchall()


def delete_custom_vehicle(conn: sqlite3.Connection, vehicle_id: str) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM custom_vehicles WHERE id = ?", (vehicle_id,))
    return cur.rowcount > 0
