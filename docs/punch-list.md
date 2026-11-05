# TagForge punch-out list

**As of 5 November 2026 — four weeks left, weeks 9 to 12, 9 November to 6 December.**

Everything still standing between what I have built and what I hand in. I have
given each item the test I will accept it on, because "done" on this project has
already meant "I think it works" once: my week 4 status report claimed the
repository was published and that only the repository layer built SQL, and
neither was true when I went back and checked. A checkbox would not have caught
that. A test does.

My estimates come to **32.5 hours**, which leaves a few hours of slack against
what I have left in the budget — the first float this project has had.

---

## Already done — not on this list

The REST surface (eleven endpoints, frozen, `docs/api.md`), the shared validation
module and its eight rules, the seven-table schema, the Tag Browser with live
search and delete, the Tag Editor reading and writing, and 58 automated checks
across three harnesses.

---

## A. CSV import and export — 11.0 h — WP5

My largest remaining block and the one carrying M4. I am splitting it across two
weeks instead of one, because I flagged the single-week dependency as a risk in
my week 7 report and then did nothing about it.

| # | Item | Est. | I will call it done when |
| --- | --- | --- | --- |
| A1 | `ImportBatch` / `ImportError` repository functions | 1.5 | A batch and its error rows write and read back. These tables have been in my schema since week 2 and I have never once exercised them |
| A2 | Import service: parse, map columns, validate each row through `validate_tag()`, write the passes and an error row per failure | 4.0 | A 20-row file with 3 deliberately broken rows gives me 17 tags, 1 batch and 3 error rows, in one call |
| A3 | `POST /imports` and `GET /imports/<id>` | 1.5 | Both are in `docs/api.md` before I write them, and both are covered in `tools/ui_client_check.py` |
| A4 | `/import` screen: file picker, column mapping, dry-run preview, commit | 3.0 | I can import a file end to end from the UI with no console errors, and the preview refuses nothing the commit would accept |
| A5 | CSV export of the browser's current filter | 1.0 | The exported file re-imports cleanly |

**M4 is met when A5 re-imports its own export with zero errors.** That round trip
is the whole claim, so I am not calling the import finished until the export
proves it.

## B. Reports — 5.0 h — WP5

Both screens are 30-line stubs with `TODO` in them today.

| # | Item | Est. | I will call it done when |
| --- | --- | --- | --- |
| B1 | TF-R01 Controller Tag List (`/reports/tag-list`) | 2.5 | It renders a selected controller's register, matches Figure 5 in my design document, and its row count agrees with `GET /tags?controller_id=` |
| B2 | TF-R02 Import Validation Report (`/reports/validation`) | 2.5 | It lists a batch's error rows with rule, field and message, and shows the enforcement map |

TF-R02 is where I have to show which rules the database backs and which rest on
my application code alone. My README already makes that claim, so the screen has
to make it true.

## C. Project maintenance screen — 2.5 h — WP4

| # | Item | Est. | I will call it done when |
| --- | --- | --- | --- |
| C1 | `/maintenance`: database path, schema version and row counts from `GET /status`; create a project; open a database file | 2.5 | The two buttons on my Tag Browser's project explorer stop being dead ends |

**M5, feature complete, is met when A, B and C are all accepted.**

## D. Testing and defect correction — 9.0 h — WP6

My three harnesses are smoke and demonstration checks, not a test suite. This is
the gap my status reports have been carrying at 21% for weeks.

| # | Item | Est. | I will call it done when |
| --- | --- | --- | --- |
| D1 | Unit tests for `validation.py` — all eight rules, including boundaries | 3.5 | Every rule has a passing case and a failing case, and the suite runs with one command |
| D2 | Integration test for the import path | 2.0 | It covers a good file, a file with bad rows, and a file with a bad header |
| D3 | Manual pass against the acceptance criteria in my design document | 1.0 | Every criterion marked pass or fail in writing, not from memory |
| D4 | Defect log and correction | 2.5 | Every defect from D1–D3 is fixed, or recorded with my reason for leaving it |

**M6, code freeze, is met when D4 closes.**

## E. Documentation and delivery — 5.0 h — WP7

| # | Item | Est. | I will call it done when |
| --- | --- | --- | --- |
| E1 | User guide: install, run, first project, import a file, read the reports | 2.0 | Someone who has never seen this project can go from clone to imported file using only the guide |
| E2 | Design document reconciled with what I actually built | 1.0 | Every figure and claim matches the code, or I have written down why it does not |
| E3 | Final screencast | 1.5 | Under the limit, covering the round trip and the shared rule set |
| E4 | Final submission | 0.5 | Repository pushed, deliverables filed |

**M7, submission, is met when E4 closes.**

---

## Risks I am carrying

**Testing and documentation now share a deadline.** Packages 6 and 7 both land on
6 December, which was never my plan — it is the consequence of the week where I
logged nothing. So I am writing E1 and E2 alongside the features in A and B
rather than saving them for the end.

**I have no float in front of package 7.** One light week in November lands on my
final deliverable instead of on a feature. My check is a commit on `main`: a week
that ends without one did not happen, whatever else I did that week, and my
status report says so.

**The import is my single largest item.** If A2 slips, M4 and M5 slip with it.
That is why it is split across weeks 9 and 10, and why A1 and A3 can be done
first and on their own.
