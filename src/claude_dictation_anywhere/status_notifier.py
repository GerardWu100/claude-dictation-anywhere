"""Linux tray icon over D-Bus: the StatusNotifierItem and dbusmenu protocols, with no GTK.

KDE Plasma shows these items natively; GNOME shows them through the AppIndicator
extension, which reads the same two protocols libappindicator speaks:

    org.kde.StatusNotifierItem  at /StatusNotifierItem   the icon, its title and tooltip
    com.canonical.dbusmenu      at /MenuBar               the menu shown on a click

The item takes the bus name org.kde.StatusNotifierItem-<pid>-1 and registers it
with org.kde.StatusNotifierWatcher (the tray host). If the host restarts (Plasma
crashed, the GNOME extension was switched off and on), the item registers again.

``jeepney`` is pure Python, so nothing has to be compiled against system headers,
unlike PyGObject. Threads: ``run()`` receives and answers calls on its own thread;
``refresh()`` may be called from any thread and sends change signals at once.
"""

import logging
import os
import threading

from jeepney import (
    DBusAddress,
    MatchRule,
    MessageType,
    new_error,
    new_method_call,
    new_method_return,
    new_signal,
)
from jeepney.bus_messages import message_bus
from jeepney.io.blocking import open_dbus_connection
from jeepney.low_level import HeaderFields
from PIL import Image

from .icon import draw_icon

log = logging.getLogger(__name__)

ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"
ITEM_INTERFACE = "org.kde.StatusNotifierItem"
MENU_INTERFACE = "com.canonical.dbusmenu"
PROPERTIES_INTERFACE = "org.freedesktop.DBus.Properties"
INTROSPECTABLE_INTERFACE = "org.freedesktop.DBus.Introspectable"
PEER_INTERFACE = "org.freedesktop.DBus.Peer"
WATCHER_NAME = "org.kde.StatusNotifierWatcher"
WATCHER = DBusAddress("/StatusNotifierWatcher", bus_name=WATCHER_NAME, interface=WATCHER_NAME)
ITEM_ID = "claude-dictation-anywhere"
DISPLAY_TITLE = "Claude Dictation Anywhere"
# Pixel sizes offered to the tray host; it picks the closest to its own size (HiDPI too).
PIXMAP_SIZES = (22, 32, 48, 64, 128)
# How often the receive loop checks for stop(), in seconds.
RECEIVE_POLL_S = 0.25
# Startup calls to the bus and the tray host; a hung host must not hang the app.
CALL_TIMEOUT_S = 5
DBUSMENU_VERSION = 3

UNKNOWN_METHOD = "org.freedesktop.DBus.Error.UnknownMethod"
UNKNOWN_PROPERTY = "org.freedesktop.DBus.Error.UnknownProperty"
INVALID_ARGS = "org.freedesktop.DBus.Error.InvalidArgs"
FAILED = "org.freedesktop.DBus.Error.Failed"

INTROSPECTION_XML = """<!DOCTYPE node PUBLIC "-//freedesktop//DTD D-BUS Object Introspection 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/introspect.dtd">
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="i" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="OverlayIconName" type="s" access="read"/>
    <property name="OverlayIconPixmap" type="a(iiay)" access="read"/>
    <property name="AttentionIconName" type="s" access="read"/>
    <property name="AttentionIconPixmap" type="a(iiay)" access="read"/>
    <property name="AttentionMovieName" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="ContextMenu"><arg name="x" type="i"/><arg name="y" type="i"/></method>
    <method name="Activate"><arg name="x" type="i"/><arg name="y" type="i"/></method>
    <method name="SecondaryActivate"><arg name="x" type="i"/><arg name="y" type="i"/></method>
    <method name="Scroll"><arg name="delta" type="i"/><arg name="orientation" type="s"/></method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus"><arg name="status" type="s"/></signal>
  </interface>
  <interface name="com.canonical.dbusmenu">
    <property name="Version" type="u" access="read"/>
    <property name="TextDirection" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconThemePath" type="as" access="read"/>
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg name="events" type="a(isvu)" direction="in"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="updatesNeeded" type="ai" direction="out"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <signal name="ItemsPropertiesUpdated">
      <arg name="updatedProps" type="a(ia{sv})"/>
      <arg name="removedProps" type="a(ias)"/>
    </signal>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
    <signal name="ItemActivationRequested">
      <arg name="id" type="i"/>
      <arg name="timestamp" type="u"/>
    </signal>
  </interface>
  <interface name="org.freedesktop.DBus.Properties">
    <method name="Get">
      <arg name="interface" type="s" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="GetAll">
      <arg name="interface" type="s" direction="in"/>
      <arg name="properties" type="a{sv}" direction="out"/>
    </method>
  </interface>
</node>
"""


def argb_pixmap(image: Image.Image) -> tuple[int, int, bytes]:
    """One ``(iiay)`` entry: width, height, and pixels as ARGB32 in network byte order."""
    red, green, blue, alpha = image.convert("RGBA").split()
    return image.width, image.height, Image.merge("RGBA", (alpha, red, green, blue)).tobytes()


def state_pixmaps(state: str) -> list[tuple[int, int, bytes]]:
    return [argb_pixmap(draw_icon(state, size)) for size in PIXMAP_SIZES]


class MenuEntry:
    """One menu row. ``label`` and ``checked`` may be callables, read each time the menu is drawn.

    ``action`` runs on its own thread when the row is clicked; None makes the row a
    greyed-out label. ``separator`` rows ignore the rest.
    """

    def __init__(self, label="", action=None, checked=None, separator=False):
        self.label, self.action, self.checked, self.separator = label, action, checked, separator

    def properties(self) -> dict:
        """The dbusmenu ``a{sv}`` for this row; values are (signature, value) variants."""
        if self.separator:
            return {"type": ("s", "separator")}
        label = self.label() if callable(self.label) else self.label
        props = {"label": ("s", label), "enabled": ("b", self.action is not None)}
        if self.checked is not None:
            props["toggle-type"] = ("s", "checkmark")
            props["toggle-state"] = ("i", 1 if self.checked() else 0)
        return props


class StatusNotifierTray:
    """A tray icon whose picture is ``draw_icon(state)`` and whose menu is ``entries``.

    Parameters
    ----------
    entries : list of MenuEntry
        Menu rows, top to bottom; their IDs are their positions, starting at 1.
    tooltip : callable returning str
        Text under the title when hovering, read on each refresh.
    """

    def __init__(self, entries: list[MenuEntry], tooltip=lambda: ""):
        self.entries = entries
        self.tooltip = tooltip
        self.state = "idle"
        self._pixmaps = state_pixmaps(self.state)
        self._revision = 1
        self._connection = None
        self._send_lock = threading.Lock()  # replies (loop thread) and signals (any thread)
        self._stopped = threading.Event()
        self.bus_name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"

    # ---- picture and properties ----

    def item_properties(self) -> dict:
        return {
            "Category": ("s", "ApplicationStatus"),
            "Id": ("s", ITEM_ID),
            "Title": ("s", DISPLAY_TITLE),
            "Status": ("s", "Active"),
            "WindowId": ("i", 0),
            "IconName": ("s", ""),
            "IconPixmap": ("a(iiay)", self._pixmaps),
            "OverlayIconName": ("s", ""),
            "OverlayIconPixmap": ("a(iiay)", []),
            "AttentionIconName": ("s", ""),
            "AttentionIconPixmap": ("a(iiay)", []),
            "AttentionMovieName": ("s", ""),
            "ToolTip": ("(sa(iiay)ss)", ("", [], DISPLAY_TITLE, self.tooltip())),
            "ItemIsMenu": ("b", True),  # a click opens the menu, as libappindicator does
            "Menu": ("o", MENU_PATH),
        }

    @staticmethod
    def menu_properties() -> dict:
        return {
            "Version": ("u", DBUSMENU_VERSION),
            "TextDirection": ("s", "ltr"),
            "Status": ("s", "normal"),
            "IconThemePath": ("as", []),
        }

    def entry_properties(self, entry_id: int) -> dict:
        """dbusmenu properties of row ``entry_id``; 0 is the invisible root."""
        if entry_id == 0:
            return {"children-display": ("s", "submenu")}
        return self.entries[entry_id - 1].properties()

    def layout(self, parent_id: int) -> tuple:
        """``(ia{sv}av)`` for ``parent_id``: the root holds every row; rows have no children."""
        children = []
        if parent_id == 0:
            children = [
                ("(ia{sv}av)", (entry_id, self.entry_properties(entry_id), []))
                for entry_id in range(1, len(self.entries) + 1)
            ]
        return (parent_id, self.entry_properties(parent_id), children)

    def known_entry(self, entry_id: int) -> bool:
        return 0 <= entry_id <= len(self.entries)

    # ---- changes from the app ----

    def set_state(self, state: str) -> None:
        """Redraw the icon and menu for ``state``; call from any thread."""
        if state != self.state:
            self.state = state
            self._pixmaps = state_pixmaps(state)
            self._emit(ITEM_PATH, ITEM_INTERFACE, "NewIcon")
        self.update_menu()

    def update_menu(self) -> None:
        """Tell the host the labels or the tick may have changed; call from any thread."""
        self._revision += 1
        self._emit(ITEM_PATH, ITEM_INTERFACE, "NewToolTip")
        self._emit(MENU_PATH, MENU_INTERFACE, "LayoutUpdated", "ui", (self._revision, 0))

    def _emit(self, path: str, interface: str, name: str, signature=None, body=()) -> None:
        if self._connection is None:
            return  # not connected yet: the host reads everything fresh on registration
        self._send(new_signal(DBusAddress(path, interface=interface), name, signature, body))

    def _send(self, message) -> None:
        connection = self._connection
        if connection is None:
            return
        try:
            with self._send_lock:
                connection.send(message)
        except OSError as error:
            log.warning("could not reach the tray host: %s", type(error).__name__)

    # ---- the D-Bus loop ----

    def run(self) -> None:
        """Connect, register, and answer the tray host until ``stop()``. Never raises."""
        try:
            connection = open_dbus_connection(bus="SESSION")
        except (OSError, KeyError, ValueError) as error:
            log.error("no session bus, so no tray icon: %s", type(error).__name__)
            return
        try:
            reply = connection.send_and_get_reply(
                message_bus.RequestName(self.bus_name), timeout=CALL_TIMEOUT_S
            )
            if reply.header.message_type == MessageType.error:
                log.error("could not take the tray bus name: %s", reply.body)
                return
            # Follow the tray host, so the icon comes back when it restarts.
            host_rule = MatchRule(
                type="signal",
                sender="org.freedesktop.DBus",
                interface="org.freedesktop.DBus",
                member="NameOwnerChanged",
                path="/org/freedesktop/DBus",
            )
            host_rule.add_arg_condition(0, WATCHER_NAME)
            connection.send_and_get_reply(message_bus.AddMatch(host_rule), timeout=CALL_TIMEOUT_S)
            self._connection = connection
            self._register()
            while not self._stopped.is_set():
                try:
                    message = connection.receive(timeout=RECEIVE_POLL_S)
                except TimeoutError:
                    continue
                self._handle(message)
        except (OSError, TimeoutError, EOFError) as error:
            log.error("the tray icon lost the session bus: %s", type(error).__name__)
        finally:
            self._connection = None
            connection.close()

    def stop(self) -> None:
        """End ``run()`` within RECEIVE_POLL_S; leaving the bus removes the icon."""
        self._stopped.set()

    def _register(self) -> None:
        self._send(new_method_call(WATCHER, "RegisterStatusNotifierItem", "s", (self.bus_name,)))

    def _handle(self, message) -> None:
        header = message.header
        if header.message_type == MessageType.signal:
            # NameOwnerChanged(name, old owner, new owner): a new tray host appeared.
            if len(message.body) == 3 and message.body[0] == WATCHER_NAME and message.body[2]:
                log.info("tray host restarted; registering the icon again")
                self._register()
            return
        if header.message_type == MessageType.error:
            log.warning("the tray host refused a call: %s", message.body)
            return
        if header.message_type != MessageType.method_call:
            return
        try:
            reply = self._answer(message)
        except Exception:
            log.exception("tray call failed")
            reply = new_error(message, FAILED, "s", ("internal error",))
        self._send(reply)

    def _answer(self, message):
        """The reply to one method call from the tray host."""
        fields = message.header.fields
        path = fields.get(HeaderFields.path)
        interface = fields.get(HeaderFields.interface)
        member = fields.get(HeaderFields.member)
        body = message.body

        if member == "Ping" and interface in (PEER_INTERFACE, None):
            return new_method_return(message)
        if member == "Introspect" and interface in (INTROSPECTABLE_INTERFACE, None):
            return new_method_return(message, "s", (INTROSPECTION_XML,))
        if interface == PROPERTIES_INTERFACE or (member in ("Get", "GetAll") and interface is None):
            return self._answer_properties(message, path, member, body)
        if path == ITEM_PATH and member in ("Activate", "SecondaryActivate", "ContextMenu"):
            return new_method_return(message)  # ItemIsMenu: the host opens the menu itself
        if path == ITEM_PATH and member == "Scroll":
            return new_method_return(message)
        if path == MENU_PATH:
            return self._answer_menu(message, member, body)
        return new_error(message, UNKNOWN_METHOD, "s", (f"no method {member} on {path}",))

    def _answer_properties(self, message, path, member, body):
        properties = {
            ITEM_PATH: (ITEM_INTERFACE, self.item_properties),
            MENU_PATH: (MENU_INTERFACE, self.menu_properties),
        }.get(path)
        if properties is None or not body or body[0] not in (properties[0], ""):
            return new_error(message, INVALID_ARGS, "s", ("no such interface here",))
        values = properties[1]()
        if member == "GetAll":
            return new_method_return(message, "a{sv}", (values,))
        if member == "Get" and len(body) == 2 and body[1] in values:
            return new_method_return(message, "v", (values[body[1]],))
        if member == "Get":
            return new_error(message, UNKNOWN_PROPERTY, "s", (f"no property {body[1:]}",))
        return new_error(message, FAILED, "s", ("properties are read-only",))

    def _answer_menu(self, message, member, body):
        if member == "GetLayout":
            parent_id = body[0]
            if not self.known_entry(parent_id):
                return new_error(message, INVALID_ARGS, "s", (f"no menu item {parent_id}",))
            return new_method_return(
                message, "u(ia{sv}av)", (self._revision, self.layout(parent_id))
            )
        if member == "GetGroupProperties":
            ids = body[0] or list(range(len(self.entries) + 1))
            found = [(i, self.entry_properties(i)) for i in ids if self.known_entry(i)]
            return new_method_return(message, "a(ia{sv})", (found,))
        if member == "GetProperty":
            entry_id, name = body
            props = self.entry_properties(entry_id) if self.known_entry(entry_id) else {}
            if name not in props:
                return new_error(message, UNKNOWN_PROPERTY, "s", (f"{entry_id} has no {name}",))
            return new_method_return(message, "v", (props[name],))
        if member == "Event":
            self._click(body[0], body[1])
            return new_method_return(message)
        if member == "EventGroup":
            unknown = [event[0] for event in body[0] if not self.known_entry(event[0])]
            for event in body[0]:
                self._click(event[0], event[1])
            return new_method_return(message, "ai", (unknown,))
        if member == "AboutToShow":
            return new_method_return(message, "b", (False,))
        if member == "AboutToShowGroup":
            return new_method_return(message, "aiai", ([], []))
        return new_error(message, UNKNOWN_METHOD, "s", (f"no menu method {member}",))

    def _click(self, entry_id: int, event_id: str) -> None:
        """Run a row's action off the D-Bus thread, so a slow action cannot freeze the tray."""
        if event_id != "clicked" or not (1 <= entry_id <= len(self.entries)):
            return
        action = self.entries[entry_id - 1].action
        if action is not None:
            threading.Thread(target=action, daemon=True, name="tray-action").start()
