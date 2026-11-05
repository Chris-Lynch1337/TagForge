# TagForge punch-out list

**As of 5 November 2026 — four weeks remaining (weeks 9 to 12, 9 November to 6 December).**

Everything still standing between the current build and submission. Each item has
an acceptance test, because "done" on this project has meant "I believe it works"
at least once already, and the week 4 status report had to be corrected when it
turned out the repository had never been pushed.

Estimates total **32.5 hours**. That leaves a few hours of slack against the
remaining budget, which is the first float this project has had.

---

## Done — not on this list

The REST surface (eleven endpoints, frozen, `docs/api.md`), the shared validation
module and its eight rules, the seven-table schema, the Tag Browser with live
search and delete, the Tag Editor reading and writing, and 58 automated checks
across three harnesses.

---

## A. CSV import and export — 11.0 h — WP5

The largest block left and the one that carries M4. Scheduled across two weeks
rather than one, because a single-week dependency was named as a risk in the
week 7 report.

| # | Item | Est. | Accepted when |
| --- | --- | --- | --- |
| A1 | `ImportBatch` / `ImportError` repository functions | 1.5 | A batch and its error rows can be written and read back; the tables have been in the schema since week 2 and have never been exercised |
| A2 | Import service: parse, map columns, validate each row through `validate_tag()`, write the passes and an error row per failure | 4.0 | A 20-row file with 3 deliberately broken rows yields 17 tags, 1 batch and 3 error rows, in one call |
| A3 | `POST /imports` and `GET /imports/<id>` | 1.5 | Both documented in `docs/api.md` before they are written, and covered in `tools/ui_client_check.py` |
| A4 | `/import` screen: file picker, column mapping, dry-run preview, commit | 3.0 | A file can be imported end to end from the UI with no console errors, and the preview refuses nothing the commit would accept |
| A5 | CSV export of the browser's current filter | 1.0 | Exported file re-imports cleanly — the round trip is M4 |

**M4 (CSV round trip) is met when A5 re-imports its own export with zero errors.**

## B. Reports — 5.0 h — WP5

Both screens are 30-line stubs today.

| # | Item | Est. | Accepted when |
| --- | --- | --- | --- |
| B1 | TF-R01 Controller Tag List (`/reports/tag-list`) | 2.5 | Renders a selected controller's register, matches the design doc's Figure 5 layout, and the row count agrees with `GET /tags?controller_id=` |
| B2 | TF-R02 Import Validation Report (`/reports/validation`) | 2.5 | Lists a batch's error rows with rule, field and message, and shows the enforcement map — which rules the database backs and which rest on application code alone |

TF-R02 is the report that has to name `ALARM_RANGE` and `LENGTH` as having no
database backstop. That claim is already in the README and needs to be true on
screen.

## C. Project maintenance screen — 2.5 h — WP4

| # | Item | Est. | Accepted when |
| --- | --- | --- | --- |
| C1 | `/maintenance`: database path, schema version and row counts from `GET /status`; create a project; open a database file | 2.5 | The two buttons on the Tag Browser's project explorer stop being dead ends |

**M5 (feature complete) is met when A, B and C are all accepted.**

## D. Testing and defect correction — 9.0 h — WP6

The three existing harnesses are demonstration and smoke checks, not a test
suite. This is the gap the week 5 status report has carried as "11%" ever since.

| # | Item | Est. | Accepted when |
| --- | --- | --- | --- |
| D1 | Unit tests for `validation.py` — all eight rules, including boundaries | 3.5 | Every rule has a passing case and a failing case; the suite runs with one command |
| D2 | Integration test for the import path | 2.0 | Covers a good file, a file with bad rows, and a file with a bad header |
| D3 | Manual test pass against the acceptance criteria in the design document | 1.0 | Every criterion marked pass or fail in writing, not from memory |
| D4 | Defect log and correction | 2.5 | Every defect found in D1–D3 is either fixed or recorded with a reason it was not |

**M6 (code freeze) is met when D4 closes.**

## E. Documentation and delivery — 5.0 h — WP7

| # | Item | Est. | Accepted when |
| --- | --- | --- | --- |
| E1 | User guide: install, run, first project, import a file, read the reports | 2.0 | Someone who has not seen the project can go from clone to imported file using only the guide |
| E2 | Design document reconciled with the as-built system | 1.0 | Every figure and claim matches the code, or the difference is stated and explained |
| E3 | Final screencast | 1.5 | Under the stated limit, covers the round trip and the shared rule set |
| E4 | Final submission | 0.5 | Repository pushed, deliverables filed |

**M7 (submission) is met when E4 closes.**

---

## Carried risks

**Testing and documentation share a deadline.** Packages 6 and 7 both land on
6 December, which was never the plan — it is the consequence of the zero week
recorded in the week 7 report. Mitigation: E1 and E2 are written alongside the
features in A and B rather than collected at the end.

**No float in front of package 7.** A light week in November lands on the final
deliverable rather than on a feature. The weekly check is a commit on `main`: a
week that ends without one has not happened, whatever else was done.

**The import is the single largest item.** If A2 slips, M4 and M5 slip with it.
It is split across weeks 9 and 10 for that reason, and A1 and A3 can be done
first and independently.
