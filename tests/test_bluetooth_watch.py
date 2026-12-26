"""A watch reports each interruption once and owns its connection even during a cancelled start."""

import asyncio
import unittest
from unittest.mock import patch

from deckpad import bluez
from deckpad.bluetooth_watch import BluetoothWatch, SERVICE_STOPPED
from tests.support.plugin_case import PluginTestCase


class WatchInterruptions(PluginTestCase):
    async def test_loss_of_the_watch_bus_is_reported_once(self):
        lost = []
        watch = BluetoothWatch(lost.append)
        await watch.start()
        self.addCleanup(watch.stop)
        watch._bus.disconnect()
        await asyncio.sleep(0.05)
        self.assertEqual(lost, [SERVICE_STOPPED])
        watch.stop()
        await self.bluez.restart()
        await asyncio.sleep(0.05)
        self.assertEqual(lost, [SERVICE_STOPPED])


class WatchStartup(unittest.IsolatedAsyncioTestCase):
    async def test_start_registers_all_matches_before_reading_the_adapter(self):
        events = []

        class Bus:
            disconnected = False

            def add_message_handler(self, _handler):
                pass

            async def wait_for_disconnect(self):
                await asyncio.Future()

            def disconnect(self):
                self.disconnected = True

        bus = Bus()

        async def connect():
            return bus

        async def add_matches(_bus, rules):
            events.append(("matches", len(rules)))

        async def find_adapter(_bus):
            events.append(("adapter",))
            return "/org/bluez/hci0", {"Powered": True}

        watch = BluetoothWatch(lambda reason: None)
        with patch.object(bluez, "connect_system_bus", side_effect=connect), \
                patch.object(bluez, "add_matches", side_effect=add_matches), \
                patch.object(bluez, "find_adapter", side_effect=find_adapter):
            await watch.start()
        self.addCleanup(watch.stop)

        self.assertEqual(events, [("matches", 3), ("adapter",)])


class CancelledWatchStart(unittest.IsolatedAsyncioTestCase):
    async def test_a_cancelled_connect_releases_its_bus(self):
        class PendingBus:
            closed = False

            async def connect(self):
                await asyncio.Future()

            def disconnect(self):
                self.closed = True

        bus = PendingBus()
        watch = BluetoothWatch(lambda reason: None)
        with patch("deckpad.bluez.MessageBus", return_value=bus):
            task = asyncio.create_task(watch.start())
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(bus.closed)
