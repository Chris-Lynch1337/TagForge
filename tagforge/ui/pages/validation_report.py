"""Import Validation Report (TF-R02) — design doc Figure 6.

Not built yet. When I come to it I follow browser.py:
  frame() → workspace() → Panels in side, tile_row() + Panels in main.
The route is registered so the nav link exists and the gap is visible
rather than hidden behind a missing page.
"""
from nicegui import ui

from tagforge.ui.components import Panel, StatusTile, empty_state, tile_row
from tagforge.ui.layout import frame, workspace


@ui.page('/reports/validation')
def validation_report_page() -> None:
    with frame('/reports/validation'):
        side, main = workspace()

        with side:
            panel = Panel('Import batch')
            with panel.body:
                ui.label('TODO').classes('tf-caption')

        with main:
            with tile_row():
                StatusTile('Rows read')
                StatusTile('Accepted')
                StatusTile('Rejected')

            body = Panel('Rejected rows')
            with body.body:
                empty_state('Not built yet')
