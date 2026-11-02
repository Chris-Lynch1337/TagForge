"""Business rules. Sits between the API routes and the repository.

Routes do HTTP. The repository does SQL. This layer decides what a request means:
it gathers the lookups a rule set needs, runs validation, and only then asks the
repository to write. Nothing here builds SQL and nothing here knows about HTTP,
so the CSV import can call the same functions the API calls.

The three queries this module used to run itself are now
repo.project_id_for_controller() and repo.data_type_id(), which is what the
design document always claimed: the repository is the only code that builds SQL.
"""
from __future__ import annotations

from typing import Any, Mapping

from tagforge.db import repository as repo
from tagforge.validation import Lookups, RuleFailure, blocking, trace, validate_tag


class ValidationError(Exception):
    """Raised when a record breaks at least one blocking rule.

    Carries the failures so the caller can render them: the API turns them into
    a 422 body, the editor into table rows, the import into rejected rows.
    """

    def __init__(self, failures: list[RuleFailure]):
        self.failures = failures
        super().__init__(f'{len(failures)} rule(s) failed')

    def as_dict(self) -> dict:
        return {'error': 'validation_failed',
                'failures': [f.as_dict() for f in self.failures]}


def _lookups_for(conn, controller_id, exclude_tag_id=None) -> Lookups:
    """Collect what validate_tag() needs, scoped to the record's own project."""
    project_id = (repo.project_id_for_controller(conn, controller_id)
                  if controller_id is not None else None)

    return Lookups(
        data_types={d['type_name']: d['is_numeric'] for d in repo.list_data_types(conn)},
        controller_ids=[c['controller_id'] for c in repo.list_controllers(conn)],
        # Areas belong to a project, so a tag may only use its own project's areas.
        area_ids=[a['area_id'] for a in repo.list_areas(conn, project_id)],
        existing_names=(repo.tag_names_on_controller(conn, controller_id, exclude_tag_id)
                        if controller_id is not None else []),
    )


def check_tag(conn, record: Mapping[str, Any], exclude_tag_id=None) -> list[RuleFailure]:
    """Run the rules without writing anything. The editor calls this on every edit."""
    controller_id = record.get('controller_id')
    controller_id = int(controller_id) if controller_id not in (None, '') else None
    return validate_tag(record, _lookups_for(conn, controller_id, exclude_tag_id))


def check_tag_trace(conn, record: Mapping[str, Any], exclude_tag_id=None) -> dict:
    """Failures plus the full pass/fail list of every rule, for the editor panel."""
    failures = check_tag(conn, record, exclude_tag_id)
    blockers = blocking(failures)
    return {
        'valid': not blockers,
        'blocking_count': len(blockers),
        'failures': [f.as_dict() for f in failures],
        'trace': trace(failures),
    }


def _storable(conn, record: Mapping[str, Any]) -> dict:
    """Turn a validated record into the column values the repository expects.

    Create and update share this so the two paths cannot drift apart: the same
    type lookup, the same empty-string-to-NULL rule, the same alarm flag.
    """
    row = dict(record)
    row['data_type_id'] = repo.data_type_id(conn, record['data_type'])
    row['alarm_enabled'] = 1 if record.get('alarm_enabled') else 0
    for key in ('area_id', 'controller_id'):
        row[key] = None if row.get(key) in ('', None) else int(row[key])
    return row


def create_tag(conn, record: Mapping[str, Any]) -> dict:
    """Validate, then write. Returns the stored tag as the browser would show it.

    This is the write path the status reports refer to: a tag goes in through
    the service layer, is committed, and can be read back.
    """
    failures = check_tag(conn, record)
    if blocking(failures):
        raise ValidationError(blocking(failures))

    tag_id = repo.create_tag(conn, _storable(conn, record))
    return repo.get_tag(conn, tag_id)


def update_tag(conn, tag_id: int, record: Mapping[str, Any]) -> dict | None:
    """Validate against the stored record, then overwrite it.

    exclude_tag_id is what makes an edit that does not rename the tag legal: without
    it the DUPLICATE rule would match the record against its own stored name and
    every save would fail. Returns None if the id does not exist, so the caller can
    tell "no such tag" from "rejected by the rules".
    """
    if repo.get_tag(conn, tag_id) is None:
        return None

    failures = check_tag(conn, record, exclude_tag_id=tag_id)
    if blocking(failures):
        raise ValidationError(blocking(failures))

    if not repo.update_tag(conn, tag_id, _storable(conn, record)):
        return None
    return repo.get_tag(conn, tag_id)


def delete_tag(conn, tag_id: int) -> bool:
    """Remove one tag. Returns False if the id does not exist.

    No validation runs on the way out: the rules describe what a stored record must
    look like, and a record that is going away has nothing left to satisfy.
    """
    return repo.delete_tag(conn, tag_id)


def browse(conn, **filters) -> dict:
    """Everything the Tag Browser needs for one render: rows plus the tile counts.

    filters are passed straight to the repository, free-text search included, so
    the three tiles and the table always describe the same query.
    """
    rows = repo.list_tags(conn, **filters)

    project_id = filters.get('project_id')
    if project_id is None and filters.get('controller_id') is not None:
        project_id = repo.project_id_for_controller(conn, filters['controller_id'])

    in_project = len(repo.list_tags(conn, project_id=project_id)) if project_id else len(
        repo.list_tags(conn))

    return {'rows': rows, 'tags_in_project': in_project, 'matching': len(rows),
            'flagged': audit_count(conn, project_id)}


def audit_count(conn, project_id=None) -> int:
    """How many stored tags would fail validation today.

    Records can go bad without being edited — an area is renamed, a rule is
    tightened. The browser's third tile reports this.
    """
    bad = 0
    for row in repo.list_tags(conn, project_id=project_id):
        if blocking(check_tag(conn, row, exclude_tag_id=row['tag_id'])):
            bad += 1
    return bad
