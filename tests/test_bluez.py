"""The single D-Bus call boundary preserves BlueZ errors and bounds unresponsive calls."""

import asyncio
import unittest
from unittest.mock import Mock, patch

from dbus_fast import Message, MessageType, Variant
from deckpad import bluez, errors


class CallBoundary(unittest.IsolatedAsyncioTestCase):
    async def test_immediate_disconnect_write_failure_is_observed(self):
        sent = asyncio.get_running_loop().create_future()
        sent.set_exception(BrokenPipeError("bus closed"))
        bus = Mock(send=Mock(return_value=sent))
        with self.assertRaises(BrokenPipeError):
            bluez.send_disconnect_device(bus, "/org/bluez/hci0/dev_AA")

    async def test_pending_disconnect_write_failure_is_logged(self):
        sent = asyncio.get_running_loop().create_future()
        bus = Mock(send=Mock(return_value=sent))
        bluez.send_disconnect_device(bus, "/org/bluez/hci0/dev_AA")
        with self.assertLogs("deckpad.bluez", level="WARNING") as logs:
            sent.set_exception(BrokenPipeError("bus closed"))
            await asyncio.sleep(0)
        self.assertIn("Disconnect write failed", logs.output[0])

    async def test_an_unresponsive_daemon_becomes_an_unavailable_error(self):
        class UnresponsiveBus:
            async def call(self, message):
                await asyncio.Future()

        with patch.object(bluez, "CALL_TIMEOUT", 0.01, create=True):
            with self.assertRaises(bluez.BluezError) as failure:
                await asyncio.wait_for(bluez.managed_objects(UnresponsiveBus()), 0.1)
        self.assertTrue(failure.exception.service_unavailable)

    async def test_a_closed_bus_becomes_an_unavailable_error(self):
        class ClosedBus:
            async def call(self, message):
                raise ConnectionError("bus closed")

        with self.assertRaises(bluez.BluezError) as failure:
            await bluez.managed_objects(ClosedBus())
        self.assertTrue(failure.exception.service_unavailable)

    async def test_bluez_error_identity_is_preserved(self):
        class RefusingBus:
            async def call(self, message):
                return Message(message_type=MessageType.ERROR, error_name="org.bluez.Error.NotPermitted",
                               reply_serial=1, signature="s", body=["Permission refused"])

        with self.assertRaises(bluez.BluezError) as failure:
            await bluez.disconnect_device(RefusingBus(), "/org/bluez/hci0/dev_AA")
        self.assertEqual(failure.exception.name, "org.bluez.Error.NotPermitted")
        self.assertEqual(failure.exception.text, "Permission refused")

    async def test_a_connect_failure_is_translated_and_closes_the_bus(self):
        class FailingBus:
            closed = False

            async def connect(self):
                raise ConnectionError("bus closed")

            def disconnect(self):
                self.closed = True

        bus = FailingBus()
        with patch.object(bluez, "MessageBus", return_value=bus):
            with self.assertRaises(errors.ControllerModeError) as failure:
                await bluez.connect_system_bus()
        self.assertEqual(failure.exception.code, "bluetooth_unavailable")
        self.assertTrue(bus.closed)

    async def test_match_registration_overlaps_independent_round_trips(self):
        both_entered = asyncio.Event()
        release = asyncio.Event()
        entered = []

        async def delayed_add_match(_bus, rule):
            entered.append(rule)
            if len(entered) == 2:
                both_entered.set()
            await release.wait()

        with patch.object(bluez, "add_match", side_effect=delayed_add_match):
            task = asyncio.create_task(bluez.add_matches(object(), ("one", "two")))
            try:
                await asyncio.wait_for(both_entered.wait(), 0.1)
            finally:
                release.set()
                await asyncio.gather(task, return_exceptions=True)
        self.assertEqual(entered, ["one", "two"])

    def test_extract_adapter_reads_one_snapshot_and_unwraps_properties(self):
        objects = {
            "/org/bluez/hci0": {
                bluez.ADAPTER: {"Powered": Variant("b", True), "Alias": Variant("s", "steamdeck")},
                bluez.GATT_MANAGER: {},
            }
        }

        path, adapter = bluez.extract_adapter(objects)

        self.assertEqual(path, "/org/bluez/hci0")
        self.assertEqual(adapter, {"Powered": True, "Alias": "steamdeck"})

    async def test_adapter_snapshot_translation_matches_find_adapter(self):
        failure = bluez.BluezError("org.freedesktop.DBus.Error.ServiceUnknown", "missing")
        with patch.object(bluez, "managed_objects", side_effect=failure):
            with self.assertRaises(errors.ControllerModeError) as translated:
                await bluez.adapter_objects(object())
        self.assertEqual(translated.exception.code, "bluetooth_unavailable")
