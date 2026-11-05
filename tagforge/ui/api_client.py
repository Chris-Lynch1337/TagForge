"""Thin wrapper over the REST API.

My screens import this and nothing else from the back end. When a screen needs a
new piece of data it gets a new function here, backed by an endpoint — never a
database call. That is the rule that keeps the API the single enforcement point
for validation; the moment one screen reaches past it, the rules have two doors.

httpx ships with NiceGUI, so this costs no extra dependency.
"""
from __future__ import annotations

import httpx

from tagforge.api import API_BASE

TIMEOUT = 5.0


class ApiError(Exception):
    """The API could not be reached, or answered with something unexpected.

    Only transport failures raise. A 404 or a 422 is an answer my screens act on,
    not an error, so those come back as a status code instead.
    """


def _get(path: str, **params):
    clean = {k: v for k, v in params.items() if v not in (None, '')}
    try:
        r = httpx.get(f'{API_BASE}{path}', params=clean, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as exc:
        raise ApiError(f'GET {path} failed: {exc}') from exc


def _body(r):
    """A 204 carries no body, so decoding one would raise. Return None instead."""
    if r.status_code == 204 or not r.content:
        return None
    return r.json()


def _write(method: str, path: str, payload: dict | None = None):
    """POST, PUT and DELETE share one shape: a status code and an optional body.

    I return the status rather than raising on it. A 422 means the rule set did
    its job and the editor has a table to fill; a 404 means someone deleted the
    record while the form was open. Both are things to show the user, not
    exceptions to handle.
    """
    try:
        r = httpx.request(method, f'{API_BASE}{path}', json=payload, timeout=TIMEOUT)
        return r.status_code, _body(r)
    except httpx.HTTPError as exc:
        raise ApiError(f'{method} {path} failed: {exc}') from exc


def _post(path: str, payload: dict):
    return _write('POST', path, payload)


# --------------------------------------------------------------- reads

def status() -> dict:
    return _get('/status')


def projects() -> list[dict]:
    return _get('/projects')


def controllers(project_id=None) -> list[dict]:
    return _get('/controllers', project_id=project_id)


def areas(project_id=None) -> list[dict]:
    return _get('/areas', project_id=project_id)


def data_types() -> list[dict]:
    return _get('/data-types')


def tags(**filters) -> dict:
    """Returns {'rows': [...], 'tags_in_project': n, 'matching': n, 'flagged': n}."""
    return _get('/tags', **filters)


def tag(tag_id: int) -> dict:
    return _get(f'/tags/{tag_id}')


# --------------------------------------------------------------- writes

def check(record: dict) -> dict:
    """Validate without writing. Returns {'valid', 'failures', 'trace', ...}."""
    _, body = _post('/tags/check', record)
    return body


def create_tag(record: dict) -> tuple[int, dict]:
    """201 with the stored tag, or 422 with the failures."""
    return _post('/tags', record)


def update_tag(tag_id: int, record: dict) -> tuple[int, dict | None]:
    """200 with the stored tag, 422 with the failures, or 404 if the id is gone."""
    return _write('PUT', f'/tags/{tag_id}', record)


def delete_tag(tag_id: int) -> tuple[int, dict | None]:
    """204 and no body on success, or 404 if the id is already gone."""
    return _write('DELETE', f'/tags/{tag_id}')
