"""Background filter-list update worker for Gloom (S4.3).

The worker is started only by an explicit user action. It never runs on the
GUI thread and never blocks startup; all validation/fallback logic lives in
the stdlib-only :mod:`gloom.adblock.lists` module.
"""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QThread, Signal

from gloom.adblock.lists import update_filter_lists


class FilterListUpdateWorker(QThread):
    """Run a filter-list check off the GUI thread and report a status key."""

    updateFinished = Signal(object)

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._cancelled = False

    def requestCancel(self) -> None:
        """Best-effort cancellation (checked between lists)."""
        self._cancelled = True

    def run(self) -> None:  # noqa: N802 - Qt API name
        cancelled: Callable[[], bool] = lambda: self._cancelled
        try:
            result = update_filter_lists(cancelled=cancelled)
        except Exception as exc:  # defensive: never leave the UI waiting
            print(f"[gloom.filterlists] update worker failed: {exc}")
            result = {
                "status_key": "adblock.update_failed",
                "applied": [],
                "failed": [],
                "checked_at": "",
            }
        self.updateFinished.emit(result)
