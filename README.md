# TagForge

A local-first database utility for creating, validating, organizing and retrieving
industrial automation tag information.

I design industrial control systems for a living, and on every project the tag list ends up
spread across the PLC program, the HMI or SCADA application, a commissioning
spreadsheet and a pile of field notes. Each copy gets edited by a different person
at a different time and none of them is authoritative. I wrote TagForge to give
that list one home, validate it on the way in, and export it back out in a
documented format.

Course project for **SDEV-435 Applied Software Practice I**, Champlain College.
All sample data in this repository is fictional.

## What works in this version

You can browse and filter tags, search by name, description or PLC address, and
create, edit and delete tags. Records are stored in SQLite and remain available
after restarting the application. The editor and API share the same validation
rules, and the browser audits stored records against those rules.

**This repository is a working prototype, not a finished release.** CSV
import/export, the two report screens and the maintenance screen are still
unfinished. Their navigation links may open placeholder screens. TagForge stores
tag information; it does not connect to a PLC or control equipment.

## Install and run

Use Python 3.10 or newer, Git (or GitHub's Download ZIP option), and a web browser.
An internet connection is needed to install the Python dependencies. Run all
commands below from the project root, where `main.py` is located.

```bash
git clone https://github.com/Chris-Lynch1337/TagForge.git
cd TagForge
```

### Windows PowerShell

Using the virtual environment's Python directly avoids activation-policy issues.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m tools.seed_demo
.\.venv\Scripts\python.exe main.py
```

### Linux or macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m tools.seed_demo
python main.py
```

The demo step loads 19 fictional tags across three controllers. It gives a new
reviewer something to work with because project maintenance is not implemented
in the UI yet. No customer data or live equipment is needed.

| Service | Address |
| --- | --- |
| NiceGUI front end | http://127.0.0.1:8001 |
| Flask tag API | http://127.0.0.1:8002/api/tags |

Keep the terminal running while using the application. Press **Ctrl+C** in that
terminal to stop it. Both services bind to `127.0.0.1`; this is a local desktop
workflow, not a network deployment with authentication or TLS.

### First walkthrough

1. Open the front end and select a controller in the project explorer.
2. Filter the tag list or search for a tag name, description or PLC address.
3. Open a tag in the editor, change a field and save it.
4. Try an invalid name or an alarm limit outside the engineering span. Review
   the validation feedback and correct the value before saving.
5. Stop and restart the application, then check that the saved change remains.

To restore the fictional demo project, stop the application and run
`python -m tools.seed_demo --reset`. **This removes and recreates the demo
project, including changes made to its tags.** Back it up first if needed.
On Windows, replace `python` in these and later commands with
`.\.venv\Scripts\python.exe` if the virtual environment is not activated.

## Data and backups

The application creates `tagforge.db` in the repository root on first use and
initializes its schema and data-type lookup. The database is excluded from Git;
cloning or pulling the repository does not transfer your working data.

For a manual backup, stop TagForge and copy `tagforge.db` to a separate location.
To restore it, stop TagForge, preserve the current database as a backup, then
replace it with your saved copy. Restart and verify the records. There is no
built-in backup or database-selection screen yet. Keep real customer data out
of the public repository.

## Architecture

Three layers, with one rule I hold myself to about who may talk to whom:

```
NiceGUI pages ──HTTP──▶ Flask routes ──▶ services ──▶ repository ──▶ SQLite
 tagforge/ui            tagforge/api     services.py   db/repository.py
```

The UI never touches SQLite. Only `db/repository.py` builds SQL — the service
layer asks it for lookups rather than running queries of its own. I let that rule
slip early on, with three raw queries sitting in `services.py` while this file
claimed otherwise, and moved them into the repository once I noticed. Business
rules live in `services.py`, so the planned CSV import can call the same functions the API
calls.

### Validation

`tagforge/validation.py` is the single rule set, and it is the piece of this
project I care most about. The editor through the API, the service write paths and
the stored-record audit use `validate_tag()`, and the rule code is the
message key — so the wording a user sees is identical no matter which caller
fired it. The planned CSV importer will reuse this module rather than duplicate the checks.

| Rule | Checks | Database backstop |
| --- | --- | --- |
| `REQUIRED` | required fields carry a value | `NOT NULL` |
| `NAME_PATTERN` | tag name is `A-Z`, `0-9`, `_` only | `CHECK` |
| `DUPLICATE` | tag name unique within its controller | `UNIQUE` |
| `TYPE_UNKNOWN` | data type exists in the lookup | `FOREIGN KEY` |
| `FK_MISSING` | controller and area resolve | `FOREIGN KEY` |
| `SCALE_ORDER` | `eu_max` greater than `eu_min` | `CHECK` |
| `ALARM_RANGE` | alarm limits inside the engineering span | — |
| `LENGTH` | text fields within their stored width | — |

Two rules have no database backstop and rest entirely on application code. I left
them that way deliberately rather than pretending the schema covers everything,
and the planned TF-R02 report will document that distinction. That report
is currently a placeholder.

### Data model

Seven tables in three groups: `Project`, `Controller` and `Tag` as the core
records; `DataType` and `EquipmentArea` as lookups; `ImportBatch` and
`ImportError` as the audit trail behind the import report. I scoped uniqueness
rather than making it global — a tag name is unique within its controller, not
across the database — because on a real site the same name legitimately appears
on more than one controller, and a database that forbids that is wrong about the
plant rather than strict.

## Development status

The budgets below are planning estimates, not measured completion percentages.
The [punch list](docs/punch-list.md) is a historical plan dated November 5, 2026;
its deadlines are not a statement that those features have shipped.


| Work package | Budget | Status |
| --- | --- | --- |
| Requirements, scope and planning | 8 h | Complete |
| Domain model and SQLite database | 12 h | Complete |
| Flask API and service layer | 18 h | Complete — reads, search, create, update, delete |
| NiceGUI user interface | 20 h | Browser and editor both read and write |
| Validation and CSV import/export | 16 h | Rule set done; import not started |
| Testing, integration, defect correction | 14 h | Smoke harness only; no unit test framework |
| Deployment, documentation, walkthrough | 12 h | README setup instructions updated; final delivery remains pending |

Still to build: CSV import/export, the two report views, and the project
maintenance screen. The REST surface is complete at eleven endpoints and I have
frozen it — see [docs/api.md](docs/api.md). Everything I have left, with the test
I will accept each item on, is in [docs/punch-list.md](docs/punch-list.md).

## Checks

```bash
python -m tools.smoke_create
```

Forty-eight checks in a throwaway database: builds the schema, creates a tag
through the service layer, reopens the file and reads it back, fires each of the
eight rules, confirms nothing was written by the rejected records, exercises
free-text search against tag name, description and PLC address including wildcard
escaping, and covers the update and delete paths — rename, re-saving an unrenamed
record, a collision, a refused edit leaving the stored row untouched, and a
deleted name becoming available again.

```bash
python -m tools.ui_client_check
```

Stop the running application before this check to free port 8002.

Starts the real API on its real port and drives it through
`tagforge/ui/api_client.py`, the module the screens call: create, update, a
refused edit, a missing id, and delete. Ten checks.

Start the application with demo data first, then run this in a second terminal:

```bash
python -m tools.demo_shared_rules
```

Sends one deliberately broken record through the service layer and through the
REST API and asserts both callers get byte-identical messages from the shared
rule set. This is the one I would show first if someone asked what the project is
actually about.

## Reusable code

- `tagforge/validation.py`: shared rules and messages for tag validation.
- `tagforge/db/repository.py`: database operations and composable tag filters.
- `tagforge/ui/components.py`: panels, status tiles and layout helpers shared
  across screens.

The API contract is documented in [docs/api.md](docs/api.md). Schema creation
lives in `tagforge/db/sqlite.py`; connection setup is in `connection.py`.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Python or `py` is not found | Install Python and reopen your terminal. On Linux/macOS use `python3` to create the environment. |
| `venv` cannot be created on Linux | Install your distribution's Python virtual-environment package, then retry. |
| Missing `nicegui`, `flask` or `httpx` | Install requirements using the same virtual environment Python that runs `main.py`. |
| Address already in use | Stop any previous TagForge process or test using ports 8001/8002 before restarting. |
| Empty browser | Run the demo seed command and select a controller. |
| API connection error | Check the startup terminal for errors; the UI needs the Flask service on port 8002. |
| Import, reports or maintenance show TODO | Those screens are not implemented in this version. |

Dependencies currently use minimum versions rather than a pinned lock file.
A future dependency update may require compatibility testing. The automated
checks cover the service/API paths; they do not replace a manual browser review.

## Author

Chris Lynch — Champlain College, SDEV-435 Applied Software Practice I.
