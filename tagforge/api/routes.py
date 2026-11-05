"""REST endpoints.

Eleven of them: reads with free-text search, and the full write path. This is the
surface I froze at M3, and docs/api.md is the contract.

A route's whole job here is HTTP — parse the request, call a service, shape the
response. No SQL and no business rules. When a route starts wanting to know
something about tags, that is a sign the decision belongs in services.py.

Writes answer the same way throughout: 404 for an id that does not exist, 422
when the shared rule set refuses the record, 409 when the database catches
something the rules did not. I keep 409 separate because it means my rules and
my schema disagree, which is my bug rather than the user's mistake.
"""
from __future__ import annotations

import sqlite3

from flask import Blueprint, current_app, g, jsonify, request

from tagforge import services
from tagforge.db import repository as repo

bp = Blueprint('api', __name__)


def db():
    """One connection per request, closed on teardown.

    SQLite connections are not safe to share across threads and the dev server is
    threaded, so I open one per request rather than holding a module-level handle.
    """
    if 'conn' not in g:
        g.conn = repo.open_database(current_app.config.get('DB_PATH')
                                    or repo.DB_PATH)
    return g.conn


@bp.teardown_request
def _close(exc):
    conn = g.pop('conn', None)
    if conn is not None:
        conn.close()


def _int(name):
    value = request.args.get(name)
    return int(value) if value not in (None, '') else None


# --------------------------------------------------------------- status

@bp.get('/status')
def get_status():
    return jsonify(repo.status(db()))


# --------------------------------------------------------------- lookups

@bp.get('/projects')
def get_projects():
    return jsonify(repo.list_projects(db()))


@bp.get('/controllers')
def get_controllers():
    return jsonify(repo.list_controllers(db(), _int('project_id')))


@bp.get('/areas')
def get_areas():
    return jsonify(repo.list_areas(db(), _int('project_id')))


@bp.get('/data-types')
def get_data_types():
    return jsonify(repo.list_data_types(db()))


# --------------------------------------------------------------- tags

@bp.get('/tags')
def get_tags():
    """Filtered tag list plus the browser's tile counts.

    Filters: project_id, controller_id, area_id, data_type, alarmed_only, search.
    search is free text and matches tag name, description or PLC address. It
    combines with the other filters rather than replacing them, so searching
    inside a controller stays inside that controller.
    """
    return jsonify(services.browse(
        db(),
        project_id=_int('project_id'),
        controller_id=_int('controller_id'),
        area_id=_int('area_id'),
        data_type=request.args.get('data_type') or None,
        alarmed_only=request.args.get('alarmed_only') in ('1', 'true', 'True'),
        search=request.args.get('search') or None,
    ))


@bp.get('/tags/<int:tag_id>')
def get_one_tag(tag_id):
    tag = repo.get_tag(db(), tag_id)
    if tag is None:
        return jsonify({'error': 'not_found', 'tag_id': tag_id}), 404
    return jsonify(tag)


@bp.post('/tags/check')
def post_check():
    """Run the rules without writing. The editor calls this as fields change.

    tag_id in the body is not the record being written — it is the record to
    exclude from the DUPLICATE check, so an existing tag does not collide with
    itself while someone edits its description.
    """
    record = request.get_json(silent=True) or {}
    exclude = record.pop('tag_id', None)
    return jsonify(services.check_tag_trace(db(), record, exclude))


@bp.post('/tags')
def post_tag():
    """Create: validate, insert, return the stored record."""
    record = request.get_json(silent=True) or {}
    try:
        return jsonify(services.create_tag(db(), record)), 201
    except services.ValidationError as exc:
        return jsonify(exc.as_dict()), 422
    except sqlite3.IntegrityError as exc:
        # The database caught something my rules did not. That is a defect in the
        # rule set rather than user error, so I report it separately from 422.
        return jsonify({'error': 'constraint_failed', 'detail': str(exc)}), 409


@bp.put('/tags/<int:tag_id>')
def put_tag(tag_id):
    """Overwrite one tag. The whole record is sent, not a patch.

    I chose PUT over PATCH because my editor submits every field it displays, so
    a field missing from the body is a field the user cleared rather than one
    they left alone. A merge would make clearing a value impossible to say.
    """
    record = request.get_json(silent=True) or {}
    record.pop('tag_id', None)          # the id comes from the path, not the body
    try:
        stored = services.update_tag(db(), tag_id, record)
    except services.ValidationError as exc:
        return jsonify(exc.as_dict()), 422
    except sqlite3.IntegrityError as exc:
        return jsonify({'error': 'constraint_failed', 'detail': str(exc)}), 409
    if stored is None:
        return jsonify({'error': 'not_found', 'tag_id': tag_id}), 404
    return jsonify(stored)


@bp.delete('/tags/<int:tag_id>')
def delete_tag(tag_id):
    """Remove one tag. 204 with no body on success, so the caller reads the status.

    Deleting an id that is already gone returns 404 rather than a quiet 204. I
    want the browser to be able to tell a stale row from a delete it just made,
    because those need different messages on screen.
    """
    if not services.delete_tag(db(), tag_id):
        return jsonify({'error': 'not_found', 'tag_id': tag_id}), 404
    return '', 204
