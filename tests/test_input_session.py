"""InputSession owns the input path of a controller mode session: controls, link monitor, interval."""

import unittest
from unittest import mock

from deckpad.input_session import CONTROLS_UNAVAILABLE, InputSession
from deckpad.link_monitor import FALLBACK_REPORT_INTERVAL


def make_session(interval_state_path=None, euid=0, adapter_index=0):
    preview = mock.Mock()
    settings = mock.Mock()
    settings.quit_combo = True
    on_change = mock.Mock()
    on_quit_combo = mock.Mock()
    session = InputSession(
        preview,
        settings,
        interval_state_path,
        on_change=on_change,
        on_quit_combo=on_quit_combo,
    )
    peripheral = mock.Mock()
    peripheral.adapter_index = adapter_index
    peripheral.send_gamepad_report.return_value = True
    patches = [
        mock.patch("deckpad.input_session.os.geteuid", return_value=euid),
        mock.patch("deckpad.input_session.DeckControls"),
        mock.patch("deckpad.input_session.LinkMonitor"),
        mock.patch("deckpad.input_session.connection_interval.ShorterInterval"),
    ]
    return session, peripheral, preview, on_quit_combo, patches


def start_patches(case, patches):
    mocks = []
    for patcher in patches:
        mocks.append(patcher.start())
        case.addCleanup(patcher.stop)
    return mocks


class InputLifecycle(unittest.TestCase):
    def test_controls_state_is_none_before_start(self):
        session, *_ = make_session()
        self.assertIsNone(session.controls_state())

    def test_start_reads_controls_and_stop_releases_everything(self):
        session, peripheral, *_ , patches = make_session(interval_state_path="/state")
        mocks = start_patches(self, patches)

        session.start(peripheral)

        deck_controls = mocks[1].return_value
        link = mocks[2].return_value
        interval = mocks[3].return_value
        deck_controls.start.assert_called_once()
        link.start.assert_called_once()
        interval.update.assert_called_once_with(False)

        session.stop()

        deck_controls.stop.assert_called_once()
        link.stop.assert_called_once()
        interval.close.assert_called_once()
        self.assertIsNone(session.controls_state())

    def test_start_without_root_skips_link_and_interval(self):
        session, peripheral, *_ , patches = make_session(interval_state_path="/state", euid=1000)
        mocks = start_patches(self, patches)

        session.start(peripheral)

        mocks[2].assert_not_called()
        mocks[3].assert_not_called()
        self.assertIsNotNone(session.controls_state())
        session.stop()

    def test_start_without_adapter_index_skips_link_and_interval(self):
        session, peripheral, *_ , patches = make_session(interval_state_path="/state", adapter_index=None)
        mocks = start_patches(self, patches)

        session.start(peripheral)

        mocks[2].assert_not_called()
        mocks[3].assert_not_called()
        session.stop()

    def test_without_a_link_the_fallback_interval_paces_reports(self):
        session, peripheral, *_ , patches = make_session(adapter_index=None)
        mocks = start_patches(self, patches)

        session.start(peripheral)

        report_interval = mocks[1].call_args[0][1]
        self.assertEqual(report_interval(), FALLBACK_REPORT_INTERVAL)
        session.stop()


class Reports(unittest.TestCase):
    def test_reports_are_sent_to_the_host_shown_and_counted(self):
        session, peripheral, preview, _, patches = make_session()
        mocks = start_patches(self, patches)
        session.start(peripheral)
        send = mocks[1].call_args[0][0]

        self.assertTrue(send(b"report"))
        peripheral.send_gamepad_report.return_value = False
        self.assertFalse(send(b"report"))

        self.assertEqual(session.diagnostics()["reports_delivered"], 1)
        self.assertEqual(session.diagnostics()["reports_undelivered"], 1)
        self.assertEqual(preview.show.call_count, 2)
        session.stop()

    def test_starting_a_new_session_restarts_the_count(self):
        session, peripheral, preview, _, patches = make_session()
        mocks = start_patches(self, patches)
        session.start(peripheral)
        send = mocks[1].call_args[0][0]
        send(b"report")
        session.stop()

        session.start(peripheral)

        self.assertEqual(session.diagnostics()["reports_delivered"], 0)
        session.stop()

    def test_reset_reports_reaches_the_controls(self):
        session, peripheral, *_ , patches = make_session()
        mocks = start_patches(self, patches)
        session.start(peripheral)

        session.reset_reports()

        mocks[1].return_value.reset_reports.assert_called_once()
        session.stop()

    def test_reset_reports_before_start_does_nothing(self):
        session, *_ = make_session()
        session.reset_reports()


class ControlsStateAndDiagnostics(unittest.TestCase):
    def test_controls_state_reports_availability(self):
        session, peripheral, *_ , patches = make_session()
        mocks = start_patches(self, patches)
        session.start(peripheral)
        deck_controls = mocks[1].return_value

        deck_controls.available = True
        self.assertEqual(session.controls_state(), {"available": True, "message": None})

        deck_controls.available = False
        self.assertEqual(session.controls_state(), {"available": False, "message": CONTROLS_UNAVAILABLE})
        session.stop()

    def test_diagnostics_shape(self):
        session, peripheral, *_ , patches = make_session()
        mocks = start_patches(self, patches)
        session.start(peripheral)
        mocks[1].return_value.available = True
        mocks[1].return_value.problem = None
        mocks[2].return_value.intervals.return_value = [0.03]

        self.assertEqual(
            session.diagnostics(),
            {
                "controls_reading": True,
                "controls_problem": None,
                "link_intervals": [0.03],
                "reports_delivered": 0,
                "reports_undelivered": 0,
            },
        )
        session.stop()


class PairingInterval(unittest.TestCase):
    def test_pairing_updates_the_interval(self):
        session, peripheral, *_ , patches = make_session(interval_state_path="/state")
        mocks = start_patches(self, patches)
        session.start(peripheral)
        interval = mocks[3].return_value
        interval.update.reset_mock()

        session.set_pairing(True)

        interval.update.assert_called_once_with(True)
        session.stop()

    def test_pairing_without_an_interval_does_nothing(self):
        session, peripheral, *_ , patches = make_session()
        start_patches(self, patches)
        session.start(peripheral)

        session.set_pairing(True)
        session.stop()

    def test_quit_combo_and_change_callbacks_reach_the_controls(self):
        session, peripheral, _, on_quit_combo, patches = make_session()
        mocks = start_patches(self, patches)
        session.start(peripheral)

        kwargs = mocks[1].call_args
        self.assertIs(kwargs[1]["on_quit_combo"], on_quit_combo)
        self.assertTrue(kwargs[1]["quit_combo_enabled"]())
        session.stop()


if __name__ == "__main__":
    unittest.main()
