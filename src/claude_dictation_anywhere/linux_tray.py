"""Expose primary activation separately from the menu on StatusNotifier hosts."""

import gi
from PIL import Image
from pystray._util.gtk import GtkIcon, mainloop

gi.require_version("Dbusmenu", "0.4")
gi.require_version("DbusmenuGtk3", "0.4")
from gi.repository import Dbusmenu, DbusmenuGtk3, Gio, GLib

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/Menu"
INTERFACE = Gio.DBusNodeInfo.new_for_xml(f"""
<node><interface name="{ITEM}">
    <method name="Activate"><arg type="i"/><arg type="i"/></method>
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconPixmap" type="a(iiay)" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <signal name="NewIcon"/>
    <signal name="NewTitle"/>
</interface></node>
""")


class LinuxIcon(GtkIcon):
    """Keep pystray's GTK loop and menu. AppIndicator treats every click as a menu."""

    _watch = None
    _menu_handle = None

    def _initialize(self):
        self._bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self._server = Dbusmenu.Server.new(MENU_PATH)
        super()._initialize()

    @mainloop
    def _show(self):
        self._registration = self._bus.register_object(
            ITEM_PATH, INTERFACE.interfaces[0], self._activate, self._property, None
        )
        self._watch = Gio.bus_watch_name_on_connection(
            self._bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self._register, None
        )

    def _register(self, bus, name, owner):
        bus.call(
            owner,
            "/StatusNotifierWatcher",
            name,
            "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (ITEM_PATH,)),
            None,
            Gio.DBusCallFlags.NONE,
            -1,
            None,
        )

    def _activate(self, bus, sender, path, interface, method, args, invocation):
        invocation.return_value(None)
        self()

    def _property(self, bus, sender, path, interface, name):
        if name == "IconPixmap":
            # StatusNotifier expects network byte order, alpha first.
            image = self.icon
            red, green, blue, alpha = image.split()
            pixels = Image.merge("RGBA", (alpha, red, green, blue)).tobytes()
            return GLib.Variant("a(iiay)", [(*image.size, pixels)])
        return {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", self.name),
            "Title": GLib.Variant("s", self.title),
            "Status": GLib.Variant("s", "Active"),
            "Menu": GLib.Variant("o", MENU_PATH),
            "ItemIsMenu": GLib.Variant("b", False),
        }[name]

    @mainloop
    def _update_menu(self):
        if hasattr(self, "_server"):
            menu = self._create_menu(self.menu)
            self._server.set_root(DbusmenuGtk3.gtk_parse_menu_structure(menu))
            self._menu_handle = menu

    @mainloop
    def _update_icon(self):
        self._icon_valid = True
        if self._watch:
            self._bus.emit_signal(None, ITEM_PATH, ITEM, "NewIcon", None)

    @mainloop
    def _update_title(self):
        if self._watch:
            self._bus.emit_signal(None, ITEM_PATH, ITEM, "NewTitle", None)

    def _hide(self):
        if self._watch:
            Gio.bus_unwatch_name(self._watch)
            self._watch = None
            self._bus.unregister_object(self._registration)

    def _finalize(self):
        self._hide()
        super()._finalize()
