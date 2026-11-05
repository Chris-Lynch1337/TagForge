"""The only module I let read or write SQLite.

Everything above this layer — services, the API, the UI — works with plain dicts
and never builds SQL. I did it this way so there is exactly one file to look in
when a query is wrong, one place where parameter binding either happens or does
not, and no reason to go hunting for a stray string-formatted statement. It also
means swapping SQLite for something else is a job in one file rather than a
rewrite.

I broke this rule once, with three queries sitting in services.py while the
design document claimed otherwise, and moved them here as project_id_for_controller()
and data_type_id(). Reads, free-text search, create, update and delete all live
here now.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Mapping

from .connection import get_connection, DB_PATH
from .sqlite import init_schema, SCHEMA_VERSION


def _rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


# --------------------------------------------------------------- status

def status(conn: sqlite3.Connection) -> dict:
    """What the header pill and the maintenance diagnostics panel need.

    I report the expected schema version alongside the stored one so a database
    built by an older copy of the application announces itself instead of failing
    strangely later.
    """
    counts = {}
    for table in ('Project', 'Controller', 'Tag', 'DataType',
                  'EquipmentArea', 'ImportBatch'):
        counts[table] = conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
    return {
        'db_path': str(DB_PATH),
        'schema_version': conn.execute('PRAGMA user_version').fetchone()[0],
        'expected_schema_version': SCHEMA_VERSION,
        'foreign_keys': bool(conn.execute('PRAGMA foreign_keys').fetchone()[0]),
        'counts': counts,
    }


# --------------------------------------------------------------- lookups

def list_data_types(conn) -> list[dict]:
    return _rows(conn.execute(
        'SELECT data_type_id, type_name, category, is_numeric '
        'FROM DataType ORDER BY data_type_id'))


def list_projects(conn) -> list[dict]:
    return _rows(conn.execute("""
        SELECT p.project_id, p.project_name, p.site_label, p.description,
               (SELECT COUNT(*) FROM Controller c
                 WHERE c.project_id = p.project_id)            AS controller_count,
               (SELECT COUNT(*) FROM Tag t
                  JOIN Controller c2 ON c2.controller_id = t.controller_id
                 WHERE c2.project_id = p.project_id)           AS tag_count
          FROM Project p
      ORDER BY p.project_name"""))


def list_controllers(conn, project_id: int | None = None) -> list[dict]:
    sql = """
        SELECT c.controller_id, c.project_id, c.controller_name, c.make, c.model,
               (SELECT COUNT(*) FROM Tag t
                 WHERE t.controller_id = c.controller_id) AS tag_count
          FROM Controller c"""
    args: list[Any] = []
    if project_id is not None:
        sql += ' WHERE c.project_id = ?'
        args.append(project_id)
    return _rows(conn.execute(sql + ' ORDER BY c.controller_name', args))


def list_areas(conn, project_id: int | None = None) -> list[dict]:
    sql = 'SELECT area_id, project_id, area_name, description FROM EquipmentArea'
    args: list[Any] = []
    if project_id is not None:
        sql += ' WHERE project_id = ?'
        args.append(project_id)
    return _rows(conn.execute(sql + ' ORDER BY area_name', args))


# --------------------------------------------------------------- tags

# I join here so the browser gets display names rather than ids, in one round
# trip. Resolving them in the UI would mean a query per row.
TAG_SELECT = """
    SELECT t.tag_id, t.controller_id, t.tag_name, t.description, t.address_path,
           t.eng_units, t.raw_min, t.raw_max, t.eu_min, t.eu_max,
           t.alarm_enabled, t.alarm_lo, t.alarm_hi, t.alarm_priority, t.notes,
           t.created_utc, t.updated_utc,
           d.type_name  AS data_type, d.is_numeric,
           t.area_id, a.area_name,
           c.controller_name, c.project_id
      FROM Tag t
      JOIN Controller c ON c.controller_id = t.controller_id
      JOIN DataType   d ON d.data_type_id  = t.data_type_id
 LEFT JOIN EquipmentArea a ON a.area_id    = t.area_id"""


# LIKE treats these as wildcards, so an engineer searching for "LT_100%" would
# get far more than they asked for — and tag names are full of underscores, so
# this is the normal case rather than an edge case. I escape them and declare the
# escape character in the clause.
LIKE_ESCAPE = str.maketrans({'\\': '\\\\', '%': '\\%', '_': '\\_'})

# Where free-text search looks. Name first, because a half-remembered tag name is
# what people actually search with. I included address_path because on a
# commissioning call the register is often the only thing anyone has in front of
# them.
SEARCH_COLUMNS = ('t.tag_name', 't.description', 't.address_path')


def _search_clause(term: str) -> tuple[str, list[str]]:
    """One OR-ed LIKE per searchable column, as a clause plus its arguments."""
    pattern = f'%{term.strip().translate(LIKE_ESCAPE)}%'
    ors = ' OR '.join(f"{col} LIKE ? ESCAPE '\\'" for col in SEARCH_COLUMNS)
    return f'({ors})', [pattern] * len(SEARCH_COLUMNS)


def list_tags(conn, *, controller_id=None, project_id=None, area_id=None,
              data_type=None, alarmed_only=False, search=None) -> list[dict]:
    """Filtered tag list. Every filter is optional and they combine with AND.

    search is free text: a substring match, case-insensitive for ASCII, against
    the columns in SEARCH_COLUMNS. It was the last of my M2 acceptance criteria
    and it sat unwired for two weeks, which made it the schedule problem of the
    middle of this project rather than a feature.
    """
    where, args = [], []
    if controller_id is not None:
        where.append('t.controller_id = ?'); args.append(controller_id)
    if project_id is not None:
        where.append('c.project_id = ?'); args.append(project_id)
    if area_id is not None:
        where.append('t.area_id = ?'); args.append(area_id)
    if data_type:
        where.append('d.type_name = ?'); args.append(data_type)
    if alarmed_only:
        where.append('t.alarm_enabled = 1')
    if search and search.strip():
        clause, like_args = _search_clause(search)
        where.append(clause); args.extend(like_args)

    sql = TAG_SELECT + (' WHERE ' + ' AND '.join(where) if where else '')
    return _rows(conn.execute(sql + ' ORDER BY t.tag_name', args))


def get_tag(conn, tag_id: int) -> dict | None:
    row = conn.execute(TAG_SELECT + ' WHERE t.tag_id = ?', (tag_id,)).fetchone()
    return dict(row) if row else None


def tag_names_on_controller(conn, controller_id: int, exclude_tag_id=None) -> list[str]:
    """Feeds the DUPLICATE rule.

    exclude_tag_id is what lets a record keep its own name. Without it an edit
    that changes nothing but the description would match the stored row and every
    save of an existing tag would fail.
    """
    sql = 'SELECT tag_name FROM Tag WHERE controller_id = ?'
    args: list[Any] = [controller_id]
    if exclude_tag_id is not None:
        sql += ' AND tag_id <> ?'
        args.append(exclude_tag_id)
    return [r['tag_name'] for r in conn.execute(sql, args).fetchall()]


def project_id_for_controller(conn, controller_id: int) -> int | None:
    """The project a controller belongs to, or None if the id is unknown.

    The service layer needs this to scope area lookups to one project. It lives
    here so that layer never has to write SQL of its own.
    """
    row = conn.execute('SELECT project_id FROM Controller WHERE controller_id = ?',
                       (controller_id,)).fetchone()
    return row['project_id'] if row else None


def data_type_id(conn, type_name: str) -> int | None:
    """Resolve a type name to its lookup id, or None if the name is unknown.

    Validation rejects unknown names before a write reaches here (TYPE_UNKNOWN),
    so None means the rules and the lookup table have drifted apart.
    """
    row = conn.execute('SELECT data_type_id FROM DataType WHERE type_name = ?',
                       (type_name,)).fetchone()
    return row['data_type_id'] if row else None


INSERT_COLUMNS = ('controller_id', 'data_type_id', 'area_id', 'tag_name',
                  'description', 'address_path', 'eng_units',
                  'raw_min', 'raw_max', 'eu_min', 'eu_max',
                  'alarm_enabled', 'alarm_lo', 'alarm_hi', 'alarm_priority', 'notes')


# updated_utc has a DEFAULT but no trigger behind it, so unless I set it on every
# UPDATE the column quietly keeps the value it was created with. I would rather
# write it here than add a trigger and have the behaviour live in two places.
TOUCH_UTC = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"


def create_tag(conn, record: Mapping[str, Any]) -> int:
    """Insert one tag and return its id. Commits, or rolls back and re-raises.

    The record arrives already validated. I still rely on the table constraints
    behind this, but as a backstop: if one of them fires it means my rule set and
    my schema disagree, which is a defect rather than a user mistake, and the API
    reports it as 409 for exactly that reason.
    """
    values = [record.get(c) for c in INSERT_COLUMNS]
    placeholders = ', '.join('?' * len(INSERT_COLUMNS))
    with conn:
        cur = conn.execute(
            f'INSERT INTO Tag ({", ".join(INSERT_COLUMNS)}) VALUES ({placeholders})',
            values)
    return cur.lastrowid


def update_tag(conn, tag_id: int, record: Mapping[str, Any]) -> bool:
    """Overwrite one tag's editable columns. Returns False if the id does not exist.

    I write every column in INSERT_COLUMNS, so a field the caller leaves out is
    cleared rather than kept. That matches how my editor submits — it sends the
    whole form, and an empty box means the user emptied it. A merge would make
    clearing a field impossible to express.
    """
    assignments = ', '.join(f'{c} = ?' for c in INSERT_COLUMNS)
    values = [record.get(c) for c in INSERT_COLUMNS] + [tag_id]
    with conn:
        cur = conn.execute(
            f'UPDATE Tag SET {assignments}, updated_utc = {TOUCH_UTC} '
            f'WHERE tag_id = ?', values)
    return cur.rowcount > 0


def delete_tag(conn, tag_id: int) -> bool:
    """Remove one tag. Returns False if the id does not exist.

    A tag is a leaf: nothing in my schema references tag_id, so there is nothing
    to cascade and no orphan left behind. I thought about a soft-delete flag and
    decided against it. Every read in the application would have to filter on it,
    and the first read I forgot would bring deleted tags back into a register
    someone was about to commission from.
    """
    with conn:
        cur = conn.execute('DELETE FROM Tag WHERE tag_id = ?', (tag_id,))
    return cur.rowcount > 0


# --------------------------------------------------------------- project setup

def create_project(conn, name: str, site_label=None, description=None) -> int:
    with conn:
        cur = conn.execute(
            'INSERT INTO Project (project_name, site_label, description) VALUES (?, ?, ?)',
            (name, site_label, description))
    return cur.lastrowid


def create_controller(conn, project_id: int, name: str, make=None, model=None) -> int:
    with conn:
        cur = conn.execute(
            'INSERT INTO Controller (project_id, controller_name, make, model) '
            'VALUES (?, ?, ?, ?)', (project_id, name, make, model))
    return cur.lastrowid


def create_area(conn, project_id: int, name: str, description=None) -> int:
    with conn:
        cur = conn.execute(
            'INSERT INTO EquipmentArea (project_id, area_name, description) '
            'VALUES (?, ?, ?)', (project_id, name, description))
    return cur.lastrowid


def open_database(db_path=DB_PATH) -> sqlite3.Connection:
    """Open (creating if needed), apply the schema, and hand back the connection.

    Safe to call on an existing database: the schema is written to be idempotent,
    which is what makes "just run it" work on a fresh machine.
    """
    conn = get_connection(db_path)
    init_schema(conn)
    return conn
