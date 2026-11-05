# TagForge REST API — frozen surface

**Frozen 5 November 2026 (M3). Schema version 1.**

Eleven endpoints under `http://127.0.0.1:8002/api`, bound to the loopback
interface only. The NiceGUI front end reaches the database only through these
endpoints, and `tagforge/ui/api_client.py` is the only module that calls them.

**What the freeze means.** The eleven endpoints below are settled: no path,
parameter, status code or response field changes shape from here, and nothing in
them is removed. The freeze is not a ban on new endpoints — it is a promise that
existing callers keep working. The CSV import needs two endpoints that do not
exist yet; they are named at the end of this document so the addition is planned
rather than discovered, and they are additive. Anything that would change one of
the eleven waits for a version 2 that this project will not reach.

## Reads

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/status` | Database path, schema version, foreign-key state, row counts per table |
| GET | `/projects` | Projects, each with its controller and tag counts |
| GET | `/controllers` | Controllers, each with its tag count. Optional `project_id` |
| GET | `/areas` | Equipment areas. Optional `project_id` |
| GET | `/data-types` | The seven seeded data types |
| GET | `/tags` | Filtered tag rows plus the browser's three tile counts |
| GET | `/tags/<id>` | One tag, joined to its controller, type and area. `404` if unknown |

`GET /tags` filters, all optional and combined with AND:

| Parameter | Meaning |
| --- | --- |
| `project_id` | Tags on any controller in this project |
| `controller_id` | Tags on this controller |
| `area_id` | Tags in this equipment area |
| `data_type` | Tags of this type, by name |
| `alarmed_only` | `1` or `true` for tags with alarming enabled |
| `search` | Substring of tag name, description or PLC address. `%` and `_` are escaped, not wildcards |

The response is `{"rows": [...], "tags_in_project": n, "matching": n, "flagged": n}`.
`flagged` is how many stored tags would fail validation today, which is the audit
count — records can go bad without being edited.

## Writes

| Method | Path | Success | Refusals |
| --- | --- | --- | --- |
| POST | `/tags/check` | `200` with `valid`, `failures`, `trace` | — |
| POST | `/tags` | `201` with the stored record | `422`, `409` |
| PUT | `/tags/<id>` | `200` with the stored record | `404`, `422`, `409` |
| DELETE | `/tags/<id>` | `204` with no body | `404` |

`POST /tags/check` writes nothing. It runs the shared rule set and returns both
the failures and a pass/fail line for every rule, which is what the editor's
validation trace shows.

`PUT` replaces the whole record rather than patching it, because the editor
submits every field it displays: a field left out of the body is a field the user
cleared. A `tag_id` in the body is ignored; the path is authoritative.

`DELETE` is a hard delete of one row. Nothing in the schema references `tag_id`,
so there is nothing to cascade. Deleting an id that is already gone is `404`
rather than a silent `204`, so the browser can tell a stale row from a real
delete.

## Status codes

| Code | Meaning |
| --- | --- |
| `404` | No record with that id. Body: `{"error": "not_found", "tag_id": n}` |
| `422` | The shared rule set refused the record. Body: `{"error": "validation_failed", "failures": [...]}` |
| `409` | A database constraint caught something the rules did not. Body: `{"error": "constraint_failed", "detail": "..."}` |

A `409` is a defect rather than user error: it means the rule set and the schema
disagree. It is reported separately so it can be told apart from a `422` in the
logs.

Each `failure` carries `field`, `value`, `rule`, `severity` and `message`. The
rule code is the message key, so the same record produces identical wording
whether it arrived from the editor, this API, the CSV import or the stored-record
audit.

## What is not here

No authentication: the API binds to `127.0.0.1` and the application is
single-user and local-first by design. No pagination: a tag register is thousands
of rows at most and the browser filters server-side. No endpoints for creating
projects, controllers or areas — those exist in the repository layer and are used
by `tools/seed_demo.py`, but the maintenance screen that would need them is not
built.

## Planned additions

Not built, and not part of the frozen surface. Named here so the CSV import work
in weeks 9 and 10 adds rather than alters:

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/imports` | Submit parsed CSV rows. Validates each through the shared rule set, writes the rows that pass and an `ImportError` per row that does not, and returns the `ImportBatch` summary |
| GET | `/imports/<id>` | One batch with its error rows — the data behind TF-R02 |

The import does not get its own rule set. It calls the same `validate_tag()` the
editor and `POST /tags` call, which is the whole point of the shared module: a
row rejected on import carries exactly the message the editor would have shown.

## Checks

```bash
python -m tools.smoke_create       # 48 checks, service layer and rule set
python -m tools.ui_client_check    # 10 checks, real socket, through the UI's client
python -m tools.demo_shared_rules  # one record, two callers, identical messages
```
