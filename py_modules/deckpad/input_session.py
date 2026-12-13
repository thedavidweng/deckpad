"""Reads the Deck's controls and paces reports to the connected host while a session runs.

Owns everything on the input path of a controller mode session: the hidraw poller, the HCI link
monitor that paces reports to what the link carries, and the adapter's shortened connection
interval, so `ControllerMode` only deals in session lifecycle.
"""

import logging
import os

from . import connection_interval
from .deck_controls import DeckControls
from .link_monitor import FALLBACK_REPORT_INTERVAL, LinkMonitor

log = logging.getLogger("deckpad.input_session")

CONTROLS_UNAVAILABLE = (
    "DeckPad cannot read the Deck's controls right now, so the connected device gets no input. DeckPad "
    "keeps trying; if this lasts, restart the Deck."
)


class InputSession:
    def __init__(self, preview, settings, interval_state_path=None, on_change=None, on_quit_combo=None):
        """`on_change()` is called when control availability changes; `on_quit_combo()` once per press
        of the quit combo."""
        self._preview = preview
        self._settings = settings
        self._interval_state_path = interval_state_path
        self._on_change = on_change
        self._on_quit_combo = on_quit_combo
        self._deck_controls = None
        self._link = None
        self._shorter_interval = None
        self._reports = _ReportCount()

    def start(self, peripheral):
        report_interval = lambda: FALLBACK_REPORT_INTERVAL  # noqa: E731
        index = peripheral.adapter_index
        # Both need root: MGMT configuration commands and HCI event filters are privileged.
        if os.geteuid() == 0 and index is not None:
            if self._interval_state_path:
                self._shorter_interval = connection_interval.ShorterInterval(index, self._interval_state_path)
                self.set_pairing(False)
            self._link = LinkMonitor(index)
            self._link.start()
            report_interval = self._link.report_interval
        self._reports = _ReportCount()

        def send(report):
            delivered = peripheral.send_gamepad_report(report)
            self._reports.count(delivered)
            self._preview.show(report)
            return delivered

        self._deck_controls = DeckControls(
            send,
            report_interval,
            self._on_change,
            on_quit_combo=self._on_quit_combo,
            quit_combo_enabled=lambda: self._settings.quit_combo,
        )
        self._deck_controls.start()

    def stop(self):
        """Synchronous, so it can run during plugin unload."""
        if self._deck_controls is not None:
            self._deck_controls.stop()
            self._deck_controls = None
        if self._link is not None:
            self._link.stop()
            self._link = None
        if self._shorter_interval is not None:
            self._shorter_interval.close()
            self._shorter_interval = None

    def set_pairing(self, pairing):
        """Pairing asks hosts for a longer interval, so nothing is dropped while they pair."""
        if self._shorter_interval is not None:
            self._shorter_interval.update(pairing)

    def reset_reports(self):
        """The host that reports went to changed, so queued reports for the old one are dropped."""
        if self._deck_controls is not None:
            self._deck_controls.reset_reports()

    def controls_state(self):
        if self._deck_controls is None:
            return None
        if self._deck_controls.available:
            return {"available": True, "message": None}
        return {"available": False, "message": CONTROLS_UNAVAILABLE}

    def diagnostics(self):
        return {
            "controls_reading": self._deck_controls.available if self._deck_controls is not None else None,
            "controls_problem": self._deck_controls.problem if self._deck_controls is not None else None,
            "link_intervals": self._link.intervals() if self._link is not None else [],
            "reports_delivered": self._reports.delivered,
            "reports_undelivered": self._reports.undelivered,
        }


class _ReportCount:
    def __init__(self):
        self.delivered = 0
        self.undelivered = 0

    def count(self, delivered):
        if delivered:
            self.delivered += 1
        else:
            self.undelivered += 1
