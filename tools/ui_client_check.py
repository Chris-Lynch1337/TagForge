"""End-to-end check of the module my screens actually call.

tools/smoke_create.py exercises the service layer in-process, which leaves a gap:
it proves the rules and the database agree, not that the thing my buttons call
works. This runs the real Flask API on its real port and drives it through
tagforge/ui/api_client.py, the only route my NiceGUI screens have to the back
end.

If this passes, Save and Delete are talking to something that works and anything
still broken is in the widgets. That is a much smaller place to look.

    python -m tools.ui_client_check
"""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tagforge.api import API_BASE, start_background     # noqa: E402
from tagforge.db import repository as repo              # noqa: E402
from tagforge.ui import api_client as api               # noqa: E402

# One realistic record, shaped the way my editor submits it: every field the form
# shows, including the raw counts a 4-20 mA analog card would actually report.
FORM = {
    'tag_name': 'HTR_ZONE1_PV', 'description': 'Heater zone 1 process value',
    'address_path': 'N7:40', 'data_type': 'REAL', 'eng_units': 'F',
    'raw_min': 6400.0, 'raw_max': 32000.0, 'eu_min': 0.0, 'eu_max': 600.0,
    'alarm_enabled': True, 'alarm_lo': 40.0, 'alarm_hi': 575.0,
    'alarm_priority': 'High', 'notes': None,
}


def main() -> int:
    db = Path(tempfile.mkdtemp()) / 'ui_check.db'
    conn = repo.open_database(db)
    project_id = repo.create_project(conn, 'UI Check', 'fictional')
    controller_id = repo.create_controller(conn, project_id, 'CC-01 MAIN')
    area_id = repo.create_area(conn, project_id, 'Heating')
    conn.close()

    start_background(db)
    for _ in range(40):                       # the thread needs a moment to bind
        try:
            api.status()
            break
        except api.ApiError:
            time.sleep(0.25)

    failed = 0

    def check(label, ok, detail=''):
        nonlocal failed
        if not ok:
            failed += 1
        print(f'{"PASS" if ok else "FAIL"}  {label}{"  " + detail if detail else ""}')

    form = {**FORM, 'controller_id': controller_id, 'area_id': area_id}

    check(f'API answers on {API_BASE}', api.status()['counts']['Tag'] == 0)

    status, body = api.create_tag(form)
    check('create_tag -> 201', status == 201, str(status))
    tag_id = body['tag_id']
    check('raw_min and raw_max round-trip',
          body['raw_min'] == 6400.0 and body['raw_max'] == 32000.0,
          f"{body['raw_min']} / {body['raw_max']}")

    status, body = api.update_tag(tag_id, {**form, 'eng_units': 'DEGF'})
    check('update_tag -> 200 with the stored record',
          status == 200 and body['eng_units'] == 'DEGF', str(status))

    # The editor saves whenever the user presses the button, so saving an
    # unchanged record has to stay legal rather than trip the DUPLICATE rule.
    status, _ = api.update_tag(tag_id, {**form, 'eng_units': 'DEGF'})
    check('saving the same record twice is still 200', status == 200, str(status))

    status, body = api.update_tag(tag_id, {**form, 'tag_name': 'Bad Name'})
    check('a refused edit -> 422 with failures the table can render',
          status == 422 and all({'field', 'rule', 'message'} <= set(f)
                                for f in body['failures']),
          f"{status} {[f['rule'] for f in body.get('failures', [])]}")

    status, _ = api.update_tag(9999, form)
    check('update_tag on a missing id -> 404', status == 404, str(status))

    status, body = api.delete_tag(tag_id)
    check('delete_tag -> 204 and no body', status == 204 and body is None, str(status))
    check('the row is gone from the browser query', api.tags()['matching'] == 0)

    status, _ = api.delete_tag(tag_id)
    check('delete_tag on a missing id -> 404', status == 404, str(status))

    print(f'\n{"all checks passed" if not failed else str(failed) + " check(s) failed"}'
          f'   scratch db: {db}')
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
