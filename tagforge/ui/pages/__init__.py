"""Importing this package registers every @ui.page route.

When I add a screen I write the module and import it here. Forgetting the
import is the reason a new page 404s while its file plainly exists.
"""
from tagforge.ui.pages import (  # noqa: F401
    browser,
    csv_import,
    editor,
    maintenance,
    tag_list_report,
    validation_report,
)
