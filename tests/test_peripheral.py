"""Session resources must be released even when connection setup or teardown is cancelled."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from dbus_fast import MessageType

from deckpad import peripheral, bluez
from tests.support.plugin_case import PluginTestCase


class ConnectedDeviceCache(unittest.TestCase):
    def test_load_update_and_removal_track_connected_device_paths(self):
        listener = peripheral._NoListener()
        target_changes = []
        listener.report_target_changed = lambda: target_changes.append(True)
        session = peripheral.Peripheral(listener=listener, paired_hosts=("02:00:00:00:00:10",))
        path = "/org/bluez/hci0/dev_02_00_00_00_00_10"
        other = "/org/bluez/hci0/dev_02_00_00_00_00_11"
        session._load_devices({
            path: {bluez.DEVICE: {"Address": "02:00:00:00:00:10", "Connected": True}},
            other: {bluez.DEVICE: {"Address": "02:00:00:00:00:11", "Connected": False}},
        })

        self.assertEqual(session._connected_devices, {path})
        self.assertEqual(session._connected_hosts(), [path])
        self.assertEqual(session.device_by_address("02:00:00:00:00:10")["path"], path)
        self.assertIsNone(session.device_by_address("02:00:00:00:00:99"))

        session._update_device(path, {"Connected": False})
        self.assertEqual(session._connected_devices, set())
        self.assertEqual(target_changes, [True])
        session._update_device(path, {"Connected": True})
        self.assertEqual(session._connected_devices, {path})
        self.assertEqual(target_changes, [True, True])

        session._on_message(SimpleNamespace(
            message_type=MessageType.SIGNAL,
            member="InterfacesRemoved",
            path="/org/bluez",
            body=(path, [bluez.DEVICE]),
        ))
        self.assertEqual(session._connected_devices, set())
        self.assertNotIn(path, session._devices)
        self.assertIsNone(session.device_by_address("02:00:00:00:00:10"))
        self.assertEqual(len(target_changes), 3)

    def test_the_address_index_tracks_an_address_change(self):
        session = peripheral.Peripheral()
        path = "/org/bluez/hci0/dev_02_00_00_00_00_10"
        session._load_devices({
            path: {bluez.DEVICE: {"Address": "02:00:00:00:00:10", "Connected": False}},
        })

        session._update_device(path, {"Address": "02:00:00:00:00:11"})

        self.assertIsNone(session.device_by_address("02:00:00:00:00:10"))
        self.assertEqual(session.device_by_address("02:00:00:00:00:11")["path"], path)

    def test_the_address_index_prefers_the_session_adapter_and_falls_back(self):
        session = peripheral.Peripheral()
        session._adapter_path = "/org/bluez/hci0"
        address = "02:00:00:00:00:10"
        adapter_path = "/org/bluez/hci0/dev_02_00_00_00_00_10"
        usb_path = "/org/bluez/hci1/dev_02_00_00_00_00_10"
        session._load_devices({
            usb_path: {bluez.DEVICE: {"Address": address, "Connected": False}},
            adapter_path: {bluez.DEVICE: {"Address": address, "Connected": False}},
        })

        self.assertEqual(session.device_by_address(address)["path"], adapter_path)
        session._update_device(usb_path, {"Alias": "usb-copy"})
        self.assertEqual(session.device_by_address(address)["path"], adapter_path)

        session._on_message(SimpleNamespace(
            message_type=MessageType.SIGNAL,
            member="InterfacesRemoved",
            path="/org/bluez",
            body=(adapter_path, [bluez.DEVICE]),
        ))
        self.assertEqual(session.device_by_address(address)["path"], usb_path)

        session._on_message(SimpleNamespace(
            message_type=MessageType.SIGNAL,
            member="InterfacesRemoved",
            path="/org/bluez",
            body=(usb_path, [bluez.DEVICE]),
        ))
        self.assertIsNone(session.device_by_address(address))

    def test_report_delivery_uses_the_cached_connected_host_state(self):
        class Gamepad:
            notifying = True
            value = b""
            emissions = 0

            def emit_properties_changed(self, _):
                self.emissions += 1

        session = peripheral.Peripheral()
        path = "/org/bluez/hci0/dev_02_00_00_00_00_10"
        session._bus = object()
        session._gamepad_input = Gamepad()
        session._hosts.add(path)
        session._load_devices({
            path: {bluez.DEVICE: {"Address": "02:00:00:00:00:10", "Connected": True}},
        })

        self.assertTrue(session.send_gamepad_report(bytes(15)))
        self.assertEqual(session._gamepad_input.emissions, 1)

        session._update_device(path, {"Connected": False})
        self.assertFalse(session.send_gamepad_report(bytes(15)))
        self.assertEqual(session._gamepad_input.emissions, 1)


class StartupSnapshot(PluginTestCase):
    async def test_start_subscribes_before_reading_one_state_snapshot(self):
        events = []
        watch_devices = bluez.watch_devices
        managed_objects = bluez.managed_objects

        async def watched(bus):
            events.append("watch")
            await watch_devices(bus)

        async def objects(bus):
            events.append("objects")
            return await managed_objects(bus)

        session = peripheral.Peripheral()
        with patch.object(bluez, "watch_devices", watched), patch.object(bluez, "managed_objects", objects):
            await session.start()
            self.addCleanup(session.close)

        self.assertEqual(events, ["watch", "objects"])

    async def test_start_replays_a_discovery_dispatched_before_the_snapshot_load(self):
        session = peripheral.Peripheral()
        managed_objects = bluez.managed_objects
        address = "02:00:00:00:00:42"
        path = "/org/bluez/hci0/dev_02_00_00_00_00_42"

        async def objects(bus):
            snapshot = await managed_objects(bus)
            session._on_message(SimpleNamespace(
                message_type=MessageType.SIGNAL,
                member="InterfacesAdded",
                path="/org/bluez",
                body=(path, {bluez.DEVICE: {"Address": address, "Connected": False}}),
            ))
            session._on_message(SimpleNamespace(
                message_type=MessageType.SIGNAL,
                member="PropertiesChanged",
                path=path,
                body=(bluez.DEVICE, {"Connected": True}, []),
            ))
            return snapshot

        with patch.object(bluez, "managed_objects", objects):
            await session.start()
            self.addCleanup(session.close)

        device = session.device_by_address(address)
        self.assertEqual(device["path"], path)
        self.assertTrue(device["Connected"])


class CancelledConnection(unittest.IsolatedAsyncioTestCase):
    async def test_cancelling_a_connect_closes_the_owned_bus(self):
        class PendingBus:
            closed = False

            async def connect(self):
                await asyncio.Future()

            def disconnect(self):
                self.closed = True

        bus = PendingBus()
        session = peripheral.Peripheral()
        with patch.object(bluez, "MessageBus", return_value=bus):
            task = asyncio.create_task(session.start())
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(bus.closed)


class CancelledTeardown(PluginTestCase):
    async def test_failed_advertisement_removal_keeps_ownership_visible(self):
        session = peripheral.Peripheral()
        await session.start()
        self.addCleanup(session.close)
        await session.advertise()
        with patch.object(bluez, "unregister_advertisement", side_effect=bluez.BluezError("org.bluez.Error.Failed", "busy")):
            with self.assertRaises(bluez.BluezError):
                await session.stop_advertising()
        self.assertEqual(session.advertising, "discoverable")
        await session.stop_advertising()
        self.assertIsNone(session.advertising)

    async def test_an_advertisement_reply_after_close_cannot_revive_session_state(self):
        session = peripheral.Peripheral()
        await session.start()
        self.addCleanup(session.close)
        register = bluez.register_advertisement

        async def closed_before_reply(*args):
            await register(*args)
            session.close()

        with patch.object(bluez, "register_advertisement", side_effect=closed_before_reply):
            await session.advertise()
        self.assertIsNone(session.advertising)
        self.assertTrue(await self.bluez.wait_until_clean(), self.bluez.registrations())

    async def test_cancelled_teardown_releases_every_registration(self):
        session = peripheral.Peripheral()
        await session.start()
        self.addCleanup(session.close)
        self.bluez.hang_unregister = True
        task = asyncio.create_task(session.stop())
        await asyncio.sleep(0.02)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(await self.bluez.wait_until_clean(), self.bluez.registrations())
