"""Business rules. Sits between the API routes and the repository.

Routes do HTTP. The repository does SQL. This layer decides what a request
means: it gathers the lookups the rule set needs, runs validation, and only then
asks the repository to write. Nothing here knows about HTTP, which is what lets
the CSV import call these same functions instead of going through my own API.

This module used to run three queries of its own while my design document
claimed the repository was the only code building SQL. They are now
repo.project_id_for_controller() and repo.data_type_id(). I would rather record
that here than quietly fix it, because the document was wrong for three weeks
and I did not notice until I went looking.
"""
from __future__ import annotations

from typing import Any, Mapping

from tagforge.db import repository as repo
from tagforge.validation import Lookups, RuleFailure, blocking, trace, validate_tag


class ValidationError(Exception):
    """Raised when a record breaks at least one blocking rule.

    It carries the failures rather than just a message, because every caller
    needs to show them differently: the API turns them into a 422 body, the
    editor into table rows, the import into rejected rows in TF-R02.
    """

    def __init__(self, failures: list[RuleFailure]):
        self.failures = failures
        super().__init__(f'{len(failures)} rule(s) failed')

    def as_dict(self) -> dict:
        return {'error': 'validation_failed',
                'failures': [f.as_dict() for f in self.failures]}


def _lookups_for(conn, controller_id, exclude_tag_id=None) -> Lookups:
    """Collect what validate_tag() needs, scoped to the record's own project.

    The scoping matters: areas belong to a project, so a tag must only be able to
    use an area from its own. Handing validation the whole table would let a tag
    on one site reference equipment on another and never fail a rule.
    """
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
    """Run the rules without writing anything.

    The editor calls this on every keystroke, which is the point: I want the user
    to see a rule fail while they are still looking at the field, not after they
    press Save.
    """
    controller_id = record.get('controller_id')
    controller_id = int(controller_id) if controller_id not in (None, '') else None
    return validate_tag(record, _lookups_for(conn, controller_id, exclude_tag_id))


def check_tag_trace(conn, record: Mapping[str, Any], exclude_tag_id=None) -> dict:
    """Failures plus the full pass/fail list of every rule, for the editor panel.

    Showing the rules that passed is deliberate. A clean record proving eight
    checks ran is more convincing than an empty failure table.
    """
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

    I pulled this out so create and update cannot drift apart. They had already
    started to: the same type lookup, the same empty-string-to-NULL rule and the
    same alarm flag written twice is two chances to fix a bug in one of them.
    """
    row = dict(record)
    row['data_type_id'] = repo.data_type_id(conn, record['data_type'])
    row['alarm_enabled'] = 1 if record.get('alarm_enabled') else 0
    for key in ('area_id', 'controller_id'):
        row[key] = None if row.get(key) in ('', None) else int(row[key])
    return row


def create_tag(conn, record: Mapping[str, Any]) -> dict:
    """Validate, then write. Returns the stored tag as the browser would show it.

    I return the stored record rather than just an id so the caller sees what the
    database actually holds, defaults and timestamps included, instead of
    assuming its own submission went in unchanged.
    """
    failures = check_tag(conn, record)
    if blocking(failures):
        raise ValidationError(blocking(failures))

    tag_id = repo.create_tag(conn, _storable(conn, record))
    return repo.get_tag(conn, tag_id)


def update_tag(conn, tag_id: int, record: Mapping[str, Any]) -> dict | None:
    """Validate against the stored record, then overwrite it.

    exclude_tag_id is what makes an ordinary edit legal. Without it the DUPLICATE
    rule matches the record against its own stored name and every save of an
    existing tag fails — which is the kind of bug that only shows up once the
    editor can actually write, so I covered it in the smoke harness.

    Returns None when the id does not exist, so the caller can tell "no such tag"
    from "the rules refused it". Those are a 404 and a 422 and they should not
    look alike.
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

    I run no validation on the way out. The rules describe what a stored record
    has to look like, and a record that is leaving has nothing left to satisfy.
    """
    return repo.delete_tag(conn, tag_id)


def browse(conn, **filters) -> dict:
    """Everything the Tag Browser needs for one render: rows plus the tile counts.

    One call, one set of filters, so the three tiles and the table can never
    disagree about what is on screen. Fetching the counts separately is how a
    table showing twelve rows ends up under a tile claiming nine.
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

    This is the check I most wanted in the application. Records go bad without
    anyone touching them: an area gets deleted, a rule gets tightened, a type is
    retired. On a real project that rot is invisible until an import or a
    commissioning run trips over it, so the browser's third tile asks the
    question continuously instead.
    """
    bad = 0
    for row in repo.list_tags(conn, project_id=project_id):
        if blocking(check_tag(conn, row, exclude_tag_id=row['tag_id'])):
            bad += 1
    return bad
