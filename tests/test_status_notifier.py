"""The Linux tray icon on a private D-Bus bus, with a stand-in tray host: no desktop needed."""

import os
import shutil
import subprocess
import threading
import time
import unittest
from unittest.mock import patch

from claude_dictation_anywhere import settings

if not settings.IS_MAC:
    from jeepney import DBusAddress, MatchRule, MessageType, new_method_call, new_method_return
    from jeepney.bus_messages import message_bus
    from jeepney.io.blocking import open_dbus_connection

    from claude_dictation_anywhere import status_notifier
    from claude_dictation_anywhere.status_notifier import MenuEntry, StatusNotifierTray

WAIT_S = 5


def wait_until(condition, timeout=WAIT_S):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


class FakeWatcher:
    """Owns org.kde.StatusNotifierWatcher and records every registered item."""

    def __init__(self):
        self.registered = []
        self.connection = open_dbus_connection(bus="SESSION")
        self.connection.send_and_get_reply(message_bus.RequestName(status_notifier.WATCHER_NAME))
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        while not self._stop.is_set():
            try:
                message = self.connection.receive(timeout=0.05)
            except TimeoutError:
                continue
            except OSError:
                return
            if message.header.message_type == MessageType.method_call:
                self.registered.append(message.body[0])
                self.connection.send(new_method_return(message))

    def close(self):
        self._stop.set()
        self.thread.join()
        self.connection.close()


@unittest.skipIf(settings.IS_MAC or not shutil.which("dbus-daemon"), "Linux with dbus-daemon")
class StatusNotifierTest(unittest.TestCase):
    def setUp(self):
        self.bus = subprocess.Popen(
            ["dbus-daemon", "--session", "--nofork", "--print-address"],
            stdout=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(self.bus.wait)
        self.addCleanup(self.bus.terminate)
        address = self.bus.stdout.readline().strip()
        environment = patch.dict(os.environ, {"DBUS_SESSION_BUS_ADDRESS": address})
        environment.start()
        self.addCleanup(environment.stop)

        self.watcher = FakeWatcher()
        self.addCleanup(lambda: self.watcher.close())
        self.clicked = threading.Event()
        self.paused = False
        self.tray = StatusNotifierTray(
            [
                MenuEntry(lambda: "Ready"),
                MenuEntry("Settings and history…", self.clicked.set),
                MenuEntry("Pause shortcut", lambda: None, checked=lambda: self.paused),
                MenuEntry(separator=True),
                MenuEntry("Quit", lambda: None),
            ],
            tooltip=lambda: "Ready",
        )
        self.runner = threading.Thread(target=self.tray.run, daemon=True)
        self.runner.start()
        self.addCleanup(self.runner.join, WAIT_S)
        self.addCleanup(self.tray.stop)
        self.assertTrue(wait_until(lambda: self.watcher.registered), "never registered")
        self.client = open_dbus_connection(bus="SESSION")
        self.addCleanup(self.client.close)

    def call(self, path, interface, member, signature=None, body=()):
        address = DBusAddress(path, bus_name=self.tray.bus_name, interface=interface)
        reply = self.client.send_and_get_reply(
            new_method_call(address, member, signature, body), timeout=WAIT_S
        )
        self.assertEqual(reply.header.message_type, MessageType.method_return, reply.body)
        return reply.body

    def item_properties(self):
        return self.call(
            "/StatusNotifierItem", "org.freedesktop.DBus.Properties", "GetAll", "s",
            ("org.kde.StatusNotifierItem",),
        )[0]  # fmt: skip

    def test_registers_its_own_bus_name(self):
        self.assertEqual(self.watcher.registered, [self.tray.bus_name])

    def test_item_properties_point_to_the_menu_and_carry_pixmaps(self):
        properties = self.item_properties()
        self.assertEqual(properties["Id"][1], "claude-dictation-anywhere")
        self.assertEqual(properties["Status"][1], "Active")
        self.assertEqual(properties["Menu"][1], "/MenuBar")
        sizes = [(width, height) for width, height, _ in properties["IconPixmap"][1]]
        self.assertEqual(sizes, [(s, s) for s in status_notifier.PIXMAP_SIZES])
        width, height, pixels = properties["IconPixmap"][1][0]
        self.assertEqual(len(pixels), width * height * 4)

    def test_pixels_are_argb_in_network_order(self):
        from PIL import Image

        _, _, pixels = status_notifier.argb_pixmap(Image.new("RGBA", (1, 1), (1, 2, 3, 4)))
        self.assertEqual(pixels, bytes([4, 1, 2, 3]))

    def test_menu_layout_has_every_row_with_labels_and_tick(self):
        revision, (root_id, root, children) = self.call(
            "/MenuBar", "com.canonical.dbusmenu", "GetLayout", "iias", (0, -1, [])
        )
        self.assertEqual(root_id, 0)
        self.assertEqual(root["children-display"][1], "submenu")
        rows = [child[1] for child in children]
        self.assertEqual([row[0] for row in rows], [1, 2, 3, 4, 5])
        self.assertEqual(rows[0][1]["label"][1], "Ready")
        self.assertFalse(rows[0][1]["enabled"][1])  # a status line, not a button
        self.assertTrue(rows[1][1]["enabled"][1])
        self.assertEqual(rows[2][1]["toggle-state"][1], 0)
        self.assertEqual(rows[3][1]["type"][1], "separator")

    def test_click_runs_the_action(self):
        self.call(
            "/MenuBar", "com.canonical.dbusmenu", "Event", "isvu", (2, "clicked", ("i", 0), 0)
        )
        self.assertTrue(self.clicked.wait(WAIT_S))

    def test_state_change_sends_new_icon_and_new_layout(self):
        rule = MatchRule(type="signal", sender=self.tray.bus_name)
        self.client.send_and_get_reply(message_bus.AddMatch(rule), timeout=WAIT_S)
        before = self.item_properties()["IconPixmap"][1][0][2]
        self.paused = True
        with self.client.filter(rule, bufsize=10) as signals:
            self.tray.set_state("paused")
            names = set()
            while len(names) < 3:
                names.add(self.client.recv_until_filtered(signals, timeout=WAIT_S).header.fields[
                    status_notifier.HeaderFields.member
                ])  # fmt: skip
        self.assertEqual(names, {"NewIcon", "NewToolTip", "LayoutUpdated"})
        self.assertNotEqual(self.item_properties()["IconPixmap"][1][0][2], before)
        _, (_, _, children) = self.call(
            "/MenuBar", "com.canonical.dbusmenu", "GetLayout", "iias", (0, -1, [])
        )
        self.assertEqual(children[2][1][1]["toggle-state"][1], 1)

    def test_registers_again_when_the_tray_host_restarts(self):
        self.watcher.close()
        self.watcher = FakeWatcher()
        self.assertTrue(wait_until(lambda: self.watcher.registered == [self.tray.bus_name]))

    def test_unknown_method_is_an_error_not_a_hang(self):
        address = DBusAddress("/MenuBar", bus_name=self.tray.bus_name, interface="x.y")
        reply = self.client.send_and_get_reply(new_method_call(address, "Nope"), timeout=WAIT_S)
        self.assertEqual(reply.header.message_type, MessageType.error)

    def test_stop_leaves_the_bus(self):
        self.tray.stop()
        self.runner.join(WAIT_S)
        self.assertFalse(self.runner.is_alive())
        reply = self.client.send_and_get_reply(
            message_bus.NameHasOwner(self.tray.bus_name), timeout=WAIT_S
        )
        self.assertFalse(reply.body[0])


if __name__ == "__main__":
    unittest.main()
