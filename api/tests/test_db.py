"""Direct tests of the `db.py` persistence layer (not through the API),
covering the atomic optimistic-concurrency contract that routes_projects.py
relies on.
"""

import sqlite3

import palletopt_api.db as db


def _insert_row(conn, project_id, now):
    db.insert_project(
        conn,
        {
            "id": project_id,
            "name": "A",
            "unit_system": "metric",
            "inputs_json": "{}",
            "selected_solution_key": None,
            "version": 1,
            "created_at": now,
            "updated_at": now,
        },
    )


def test_update_project_conditional_write_is_atomic(db_path):
    """Two calls to `update_project` with the same `expected_version` must
    affect exactly one row between them: the first succeeds and bumps the
    version, the second (now stale) affects zero rows rather than silently
    clobbering the first write.
    """
    db.init_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        now = "2024-01-01T00:00:00+00:00"
        _insert_row(conn, "p1", now)

        update_row = {
            "id": "p1",
            "name": "B",
            "unit_system": "metric",
            "inputs_json": "{}",
            "selected_solution_key": None,
            "updated_at": now,
            "expected_version": 1,
        }

        first = db.update_project(conn, update_row)
        assert first == 1

        second = db.update_project(conn, update_row)
        assert second == 0

        row = db.get_project(conn, "p1")
        assert row["version"] == 2
        assert row["name"] == "B"
    finally:
        conn.close()


def test_update_project_missing_id_affects_zero_rows(db_path):
    db.init_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        update_row = {
            "id": "does-not-exist",
            "name": "B",
            "unit_system": "metric",
            "inputs_json": "{}",
            "selected_solution_key": None,
            "updated_at": "2024-01-01T00:00:00+00:00",
            "expected_version": 1,
        }
        assert db.update_project(conn, update_row) == 0
    finally:
        conn.close()
