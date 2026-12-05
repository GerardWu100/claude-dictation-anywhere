"""Tray / menu-bar icon: a microphone whose colour shows the state, plus a small menu.

Linux talks to the desktop's tray over D-Bus (status_notifier.py): KDE Plasma shows
it as is, GNOME needs the AppIndicator extension, which most distributions ship.
macOS uses the menu bar through pystray.
"""

import threading

from .hotkeys import describe_shortcut
from .settings import IS_MAC

if IS_MAC:
    import pystray
    from PyObjCTools.AppHelper import callAfter

    from .icon import draw_icon
else:
    from .status_notifier import MenuEntry, StatusNotifierTray

APP_TITLE = "Claude Dictation Anywhere"
STATE_TITLES = {
    "idle": "Ready",
    "starting": "Starting Claude Code…",
    "listening": "Listening…",
    "transcribing": "Transcribing…",
    "paused": "Paused",
    "capturing": "Press the new shortcut…",
    "failed": "Stopped working; restart the app",
}


def state_title(controller) -> str:
    return STATE_TITLES.get(controller.state, "")


def shortcut_label(controller) -> str:
    return "Shortcut: " + describe_shortcut(controller.settings["shortcut_key"])


class TrayIcon:
    """``run()`` blocks until ``stop()``; on macOS call it on the main thread."""

    def __init__(self, controller, open_settings, quit_app):
        self.controller = controller
        if IS_MAC:
            self.icon = self._mac_icon(controller, open_settings, quit_app)
        else:
            self.icon = StatusNotifierTray(
                [
                    MenuEntry(lambda: state_title(controller)),
                    MenuEntry(lambda: shortcut_label(controller)),
                    MenuEntry("Settings and history…", open_settings),
                    MenuEntry(
                        "Pause shortcut",
                        lambda: controller.set_paused(not controller.paused),
                        checked=lambda: controller.paused,
                    ),
                    MenuEntry(separator=True),
                    MenuEntry("Quit", quit_app),
                ],
                tooltip=lambda: state_title(controller),
            )
        controller.on_change.append(self.refresh)

    @staticmethod
    def _mac_icon(controller, open_settings, quit_app):
        menu = pystray.Menu(
            pystray.MenuItem(lambda _: state_title(controller), None, enabled=False),
            pystray.MenuItem(lambda _: shortcut_label(controller), None, enabled=False),
            pystray.MenuItem("Settings and history…", lambda: open_settings(), default=True),
            pystray.MenuItem(
                "Pause shortcut",
                lambda: controller.set_paused(not controller.paused),
                checked=lambda _: controller.paused,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: quit_app()),
        )
        return pystray.Icon("claude-dictation-anywhere", draw_icon("idle"), APP_TITLE, menu)

    def refresh(self, controller) -> None:
        if not IS_MAC:
            self.icon.set_state(controller.state)
            return
        if threading.current_thread() is not threading.main_thread():
            callAfter(self.refresh, controller)
            return
        self.icon.icon = draw_icon(controller.state)
        self.icon.title = f"{APP_TITLE}: {state_title(controller)}"
        self.icon.update_menu()

    def run(self) -> None:
        if IS_MAC:
            # pystray runs setup on a worker; AppKit visibility belongs on the main loop.
            self.icon.run(setup=lambda icon: callAfter(setattr, icon, "visible", True))
        else:
            self.icon.run()

    def stop(self) -> None:
        if IS_MAC and threading.current_thread() is not threading.main_thread():
            callAfter(self.stop)
            return
        self.icon.stop()
