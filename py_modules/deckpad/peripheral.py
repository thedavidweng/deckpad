"""Everything DeckPad registers with BlueZ for one controller mode session.

Each session owns its own system-bus connection. BlueZ binds every registration to the connection
that made it, so closing the connection is the backstop that releases anything a failed or
interrupted teardown left behind.
"""

import asyncio
import logging
import os

from dbus_fast import MessageType

from . import bluez, device_id, errors, gatt, identity
from .advertisement import Advertisement
from .agent import CAPABILITY, PairingAgent

log = logging.getLogger("deckpad.peripheral")

APP_PATH = "/io/github/thedavidweng/deckpad/app"
AGENT_PATH = "/io/github/thedavidweng/deckpad/agent"
ADVERTISEMENT_PATH = "/io/github/thedavidweng/deckpad/advertisement"

REPORT_REFERENCE = gatt.uuid16("2908")
_REPORT_TYPE_INPUT = 0x01
_REPORT_TYPE_OUTPUT = 0x02

_DEVICE_KEYS = ("Address", "Alias", "Name", "Connected", "Paired")

# Fixed ATT handles for DeckPad's services. Without them bluetoothd puts each registration above the
# highest handle it has ever used, so every controller mode session moves the services. Paired hosts
# keep their GATT cache and trust the Database Hash, which bluetoothd 5.83 stops updating once its
# handles pass 1023 (one writev with an iovec per handle), so they would keep using handles that no
# longer exist. The handles stay below 1024 and are spaced so the HID service can grow.
HID_HANDLE = 0x0200
BATTERY_HANDLE = 0x0230
DEVICE_INFORMATION_HANDLE = 0x0240


def build_application(on_host=None):
    """HID-over-GATT gamepad, plus Battery and Device Information services."""
    app = gatt.Application(APP_PATH, on_host)

    hid = app.add_service(gatt.uuid16("1812"), HID_HANDLE)
    # bcdHID 1.11, country 0, flags: NormallyConnectable.
    hid.add_characteristic(gatt.uuid16("2a4a"), ["encrypt-read"], bytes([0x11, 0x01, 0x00, 0x02]))
    hid.add_characteristic(gatt.uuid16("2a4b"), ["encrypt-read"], identity.REPORT_MAP)
    # Hosts write suspend/exit-suspend here; there is nothing to do about it.
    hid.add_characteristic(gatt.uuid16("2a4c"), ["write-without-response"], b"\x00")
    hid.add_characteristic(gatt.uuid16("2a4e"), ["read", "write-without-response"], b"\x01")
    # `notify` rather than `encrypt-notify`: the encrypted reads already make the host bond first.
    gamepad = hid.add_characteristic(
        gatt.uuid16("2a4d"), ["encrypt-read", "notify"], identity.NEUTRAL_GAMEPAD_REPORT
    )
    gamepad.add_descriptor(REPORT_REFERENCE, ["read"], bytes([identity.INPUT_REPORT_ID, _REPORT_TYPE_INPUT]))
    app.gamepad_input = gamepad
    rumble = hid.add_characteristic(
        gatt.uuid16("2a4d"),
        ["encrypt-read", "encrypt-write", "write-without-response"],
        bytes(identity.OUTPUT_REPORT_SIZE),
    )
    rumble.add_descriptor(REPORT_REFERENCE, ["read"], bytes([identity.OUTPUT_REPORT_ID, _REPORT_TYPE_OUTPUT]))

    battery = app.add_service(gatt.uuid16("180f"), BATTERY_HANDLE)
    battery.add_characteristic(gatt.uuid16("2a19"), ["read", "notify"], bytes([100]))

    dis = app.add_service(gatt.uuid16("180a"), DEVICE_INFORMATION_HANDLE)
    dis.add_characteristic(gatt.uuid16("2a50"), ["read"], identity.PNP_ID)
    return app


async def restore_leftover_device_id():
    """Undo a DeviceID override that a killed DeckPad process left in bluetoothd.

    Decky SIGKILLs plugins that are slow to stop (for instance during a full loader shutdown).
    """
    if os.geteuid() != 0:
        return
    try:
        async with bluez.temporary_connection() as bus:
            _path, adapter = await bluez.find_adapter(bus)
            pid = await bluez.service_pid(bus)
            if device_id.restore_leftover(pid, adapter.get("Modalias"), identity.DEVICE_ID):
                log.info("Restored bluetoothd's DeviceID left over from a previous run")
    except Exception as e:
        log.info("Could not check bluetoothd's DeviceID: %r", e)


class _NoListener:
    def pairing_requested(self, device):
        return False

    def service_requested(self, device):
        return False

    def device_changed(self, path, before, after):
        pass

    def device_removed(self, path, device):
        pass

    def report_target_changed(self):
        pass


class Peripheral:
    """`listener` decides pairing and service authorization requests, and is told about Device1 changes."""

    def __init__(self, listener=None, paired_hosts=()):
        self._listener = listener or _NoListener()
        self._paired_hosts = paired_hosts
        self._bus = None
        self._adapter_path = None
        self.local_name = None
        # Remote devices as bluetoothd reports them, keyed by object path.
        self._devices = {}
        self._by_address = {}
        self._address_paths = {}
        self._connected_devices = set()
        self._defer_device_updates = False
        self._deferred_device_messages = []
        # Devices that paired with DeckPad or used its GATT service in this session.
        self._hosts = set()
        self._advertising = False
        self._advertisement = None
        self._advertising_lock = asyncio.Lock()
        self._device_id_override = None
        self._gamepad_input = None
        # Teardown steps, run newest first.
        self._undo = []

    async def start(self):
        try:
            await self._start()
        except BaseException:
            await self.stop()
            raise

    async def _start(self):
        self._bus = await bluez.connect_system_bus()
        bus = self._bus
        try:
            self._defer_device_updates = True
            bus.add_message_handler(self._on_message)
            await bluez.watch_devices(bus)
            objects = await bluez.adapter_objects(bus)
            self._adapter_path, adapter = bluez.extract_adapter(objects)
            if not adapter.get("Powered"):
                raise errors.bluetooth_off()
            # Hosts show the advertised name while scanning and the adapter's alias (the GAP name) once
            # connected, so advertise the alias to keep the two the same.
            self.local_name = adapter.get("Alias") or adapter.get("Name") or "Steam Deck"
            self._load_devices(objects)
            # A signal dispatched after the snapshot reply but before this coroutine resumes is newer
            # than the snapshot; replay deferred signals after loading it so that state is not erased.
            self._apply_deferred_device_messages()
            self._defer_device_updates = False

            app = build_application(self._host_seen)
            agent = PairingAgent(self._allow_pairing, self._allow_service, [s.UUID for s in app.services])
            bus.export(AGENT_PATH, agent)
            await bluez.register_agent(bus, AGENT_PATH, CAPABILITY)
            self._undo.append(("unregister agent", lambda: bluez.unregister_agent(bus, AGENT_PATH)))
            await bluez.request_default_agent(bus, AGENT_PATH)

            app.export(bus)
            self._gamepad_input = app.gamepad_input
            self._gamepad_input.on_notify_changed = self._listener.report_target_changed
            adapter_path = self._adapter_path
            await bluez.register_application(bus, adapter_path, APP_PATH)
            self._undo.append(
                ("unregister application", lambda: bluez.unregister_application(bus, adapter_path, APP_PATH))
            )
            self._advertisement = Advertisement(self.local_name)
            bus.export(ADVERTISEMENT_PATH, self._advertisement)
            await self._override_device_id(adapter.get("Modalias"))
        except bluez.BluezError as e:
            if e.service_unavailable:
                raise errors.bluetooth_unavailable(str(e)) from e
            raise errors.start_failed(str(e)) from e

    async def _override_device_id(self, modalias):
        if os.geteuid() != 0:
            log.info("Not running as root; Hosts may read BlueZ's DeviceID instead of the Controller Identity")
            return
        pid = await bluez.service_pid(self._bus)
        self._device_id_override = device_id.override(pid, modalias, identity.DEVICE_ID)

    def _restore_device_id(self):
        if self._device_id_override is not None and self._device_id_override.restore():
            self._device_id_override = None

    @property
    def adapter_index(self):
        """None before start."""
        return bluez.adapter_index(self._adapter_path)

    async def advertise(self, discoverable=True):
        """Discoverable for pairing mode, or only connectable for paired hosts.

        Switching between the two re-registers the advertisement. Calls are serialised, so the last
        one wins even when callers race.
        """
        async with self._advertising_lock:
            if self._bus is None:
                return
            if self._advertising and self._advertisement.discoverable == discoverable:
                return
            await self._unregister_advertisement()
            self._advertisement.discoverable = discoverable
            bus = self._bus
            await bluez.register_advertisement(bus, self._adapter_path, ADVERTISEMENT_PATH)
            if self._bus is bus:
                self._advertising = True

    async def stop_advertising(self):
        async with self._advertising_lock:
            await self._unregister_advertisement()

    @property
    def advertising(self):
        """None, "discoverable", or "connectable"."""
        if not self._advertising:
            return None
        return "discoverable" if self._advertisement.discoverable else "connectable"

    async def _unregister_advertisement(self):
        if not self._advertising or self._bus is None:
            return
        try:
            await bluez.unregister_advertisement(self._bus, self._adapter_path, ADVERTISEMENT_PATH)
        except bluez.BluezError as e:
            if e.name != "org.bluez.Error.DoesNotExist":
                raise
        self._advertising = False

    def send_gamepad_report(self, report):
        """Returns False if no host is listening. Hosts that poll with ReadValue get the latest value
        either way."""
        gamepad = self._gamepad_input
        if gamepad is None or self._bus is None:
            return False
        gamepad.value = report
        if not gamepad.notifying or not self._has_connected_host():
            return False
        gamepad.emit_properties_changed({"Value": report})
        return True

    async def disconnect_device(self, path):
        if self._bus is not None:
            await bluez.disconnect_device(self._bus, path)

    async def remove_device(self, path):
        if self._bus is not None:
            await bluez.remove_device(self._bus, self._adapter_path, path)

    def _is_host_path(self, path):
        return path in self._hosts or self._devices.get(path, {}).get("Address") in self._paired_hosts

    def _connected_host_paths(self):
        return {path for path in self._connected_devices if self._is_host_path(path)}

    def _has_connected_host(self):
        return any(self._is_host_path(path) for path in self._connected_devices)

    def _connected_hosts(self):
        return sorted(self._connected_host_paths())

    async def stop(self):
        """Safe to call repeatedly.

        Connected hosts are disconnected first: if the application just disappears, the host keeps a
        stale link and does not rebuild its controller until that link drops.
        """
        try:
            if self._bus is not None:
                for path in self._connected_hosts():
                    try:
                        await bluez.disconnect_device(self._bus, path)
                    except bluez.BluezError as e:
                        log.warning("Could not disconnect %s: %s", path, e)
                await self.stop_advertising()
            self._restore_device_id()
            while self._undo:
                label, step = self._undo.pop()
                try:
                    await step()
                except Exception as e:
                    log.warning("Teardown step %r failed: %r", label, e)
        finally:
            self.close()

    def close(self):
        """Drop the bus connection immediately; BlueZ then releases anything still registered.

        Disconnect requests go out without waiting for replies, so this works when the event loop can
        no longer run (plugin unload).
        """
        self._undo.clear()
        self._defer_device_updates = False
        self._deferred_device_messages.clear()
        if self._bus is not None:
            for path in self._connected_hosts():
                try:
                    bluez.send_disconnect_device(self._bus, path)
                except Exception as e:
                    log.warning("Could not disconnect %s: %r", path, e)
            self._bus.disconnect()
            self._bus = None
        self._advertising = False
        self._restore_device_id()

    def _allow_pairing(self, path):
        device = self._device(path)
        allowed = self._listener.pairing_requested(device)
        if allowed:
            self._host_seen(path)
        return allowed

    def _host_seen(self, path):
        if path not in self._hosts and self._allow_service(path):
            self._hosts.add(path)
            if path in self._connected_devices:
                self._listener.report_target_changed()

    def _allow_service(self, path):
        return self._listener.service_requested(self._device(path))

    def _device(self, path):
        return dict(self._devices.get(path, {}), path=path)

    def devices(self):
        return [self._device(path) for path in sorted(self._devices)]

    def device_by_address(self, address):
        """The Device1 properties for an address, or None, without scanning every device."""
        path = self._by_address.get(address)
        if path is None or path not in self._devices:
            return None
        return self._device(path)

    def _address_path_preference(self, path):
        on_session_adapter = self._adapter_path and path.startswith(self._adapter_path + "/")
        return (not on_session_adapter, path)

    def _add_address_index(self, address, path):
        paths = self._address_paths.setdefault(address, set())
        paths.add(path)
        self._by_address[address] = min(paths, key=self._address_path_preference)

    def _remove_address_index(self, address, path):
        paths = self._address_paths.get(address)
        if paths is None:
            if self._by_address.get(address) == path:
                self._by_address.pop(address, None)
            return
        paths.discard(path)
        if paths:
            self._by_address[address] = min(paths, key=self._address_path_preference)
        else:
            self._address_paths.pop(address, None)
            self._by_address.pop(address, None)

    def _load_devices(self, objects):
        self._devices.clear()
        self._by_address.clear()
        self._address_paths.clear()
        self._connected_devices.clear()
        for path, interfaces in objects.items():
            if bluez.DEVICE in interfaces:
                device = _pick(bluez.device_properties(interfaces[bluez.DEVICE]))
                self._devices[path] = device
                if device.get("Address"):
                    self._add_address_index(device["Address"], path)
                if device.get("Connected"):
                    self._connected_devices.add(path)

    def _is_device_message(self, msg):
        if msg.member == "PropertiesChanged":
            return bool(msg.body) and msg.body[0] == bluez.DEVICE
        if msg.member in ("InterfacesAdded", "InterfacesRemoved"):
            return bluez.DEVICE in msg.body[1]
        return False

    def _apply_deferred_device_messages(self):
        while self._deferred_device_messages:
            deferred = self._deferred_device_messages
            self._deferred_device_messages = []
            for msg in deferred:
                self._apply_device_message(msg)

    def _on_message(self, msg):
        if msg.message_type != MessageType.SIGNAL:
            return False
        if self._defer_device_updates and self._is_device_message(msg):
            self._deferred_device_messages.append(msg)
        else:
            self._apply_device_message(msg)
        return False

    def _apply_device_message(self, msg):
        if msg.member == "PropertiesChanged" and msg.body and msg.body[0] == bluez.DEVICE:
            self._update_device(msg.path, bluez.device_properties(msg.body[1]))
        elif msg.member == "InterfacesAdded" and bluez.DEVICE in msg.body[1]:
            self._update_device(msg.body[0], bluez.device_properties(msg.body[1][bluez.DEVICE]))
        elif msg.member == "InterfacesRemoved" and bluez.DEVICE in msg.body[1]:
            targets = self._connected_host_paths()
            device = self._device(msg.body[0])
            self._devices.pop(msg.body[0], None)
            if device.get("Address"):
                self._remove_address_index(device["Address"], msg.body[0])
            self._connected_devices.discard(msg.body[0])
            if targets != self._connected_host_paths():
                self._listener.report_target_changed()
            try:
                self._listener.device_removed(msg.body[0], device)
            except Exception:
                log.exception("Device removal handler failed for %s", msg.body[0])

    def _update_device(self, path, changes):
        targets = self._connected_host_paths()
        before = self._device(path)
        old_address = before.get("Address")
        self._devices[path] = dict(self._devices.get(path, {}), **_pick(changes))
        after = self._device(path)
        new_address = after.get("Address")
        if old_address != new_address and old_address:
            self._remove_address_index(old_address, path)
        if new_address:
            self._add_address_index(new_address, path)
        if after.get("Connected"):
            self._connected_devices.add(path)
        else:
            self._connected_devices.discard(path)
        try:
            self._listener.device_changed(path, before, after)
        except Exception:
            log.exception("Device change handler failed for %s", path)
        if targets != self._connected_host_paths():
            self._listener.report_target_changed()


def _pick(props):
    return {k: props[k] for k in _DEVICE_KEYS if k in props}
