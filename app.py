"""Menubar app entry point.

Run: python3 app.py

Shows a small icon in the macOS menubar. Click it to toggle on/off,
switch cursor source, or pick the click gesture. All settings persist
to ~/Library/Application Support/handsfree-menubar/settings.json.

No browser tab, no always-on web UI. The menubar IS the UI.
"""
from __future__ import annotations

import sys

import rumps

import settings
from worker import Worker


ICON_ON = "🖐"
ICON_OFF = "🫥"


class HandsfreeApp(rumps.App):
    def __init__(self):
        settings.load()
        super().__init__(
            name="handsfree",
            title=ICON_ON if settings.get("enabled") else ICON_OFF,
            quit_button=None,
        )
        self.worker = Worker()
        self.worker.start()

        self._toggle_item = rumps.MenuItem(
            "Enabled", callback=self._on_toggle,
        )
        self._toggle_item.state = bool(settings.get("enabled"))

        self._cursor_finger = rumps.MenuItem(
            "Cursor: Finger", callback=self._set_cursor_finger,
        )
        self._cursor_head = rumps.MenuItem(
            "Cursor: Head", callback=self._set_cursor_head,
        )
        self._cursor_off = rumps.MenuItem(
            "Cursor: Off", callback=self._set_cursor_off,
        )
        self._click_brow = rumps.MenuItem(
            "Click: Brow raise", callback=self._set_click_brow,
        )
        self._click_blink = rumps.MenuItem(
            "Click: Blink", callback=self._set_click_blink,
        )
        self._click_off = rumps.MenuItem(
            "Click: Off", callback=self._set_click_off,
        )

        self._sens_item = rumps.MenuItem(
            self._sens_title(), callback=self._cycle_sens,
        )

        self.menu = [
            self._toggle_item,
            None,
            rumps.MenuItem("— Cursor —"),
            self._cursor_finger,
            self._cursor_head,
            self._cursor_off,
            None,
            rumps.MenuItem("— Click —"),
            self._click_brow,
            self._click_blink,
            self._click_off,
            None,
            self._sens_item,
            None,
            rumps.MenuItem("About", callback=self._about),
            rumps.MenuItem("Quit", callback=self._quit),
        ]
        self._refresh_checks()

    # --- helpers ---
    def _sens_title(self) -> str:
        v = float(settings.get("cursor_sensitivity") or 0.7)
        return f"Sensitivity: {v:.1f}"

    def _refresh_checks(self):
        src = settings.get("cursor_source")
        self._cursor_finger.state = src == "finger"
        self._cursor_head.state = src == "head"
        self._cursor_off.state = src == "off"
        g = settings.get("click_gesture")
        self._click_brow.state = g == "brow"
        self._click_blink.state = g == "blink"
        self._click_off.state = g == "off"
        self._toggle_item.state = bool(settings.get("enabled"))
        self._sens_item.title = self._sens_title()
        self.title = ICON_ON if settings.get("enabled") else ICON_OFF

    # --- callbacks ---
    def _on_toggle(self, _):
        settings.set("enabled", not settings.get("enabled"))
        self._refresh_checks()

    def _set_cursor_finger(self, _):
        settings.set("cursor_source", "finger"); self._refresh_checks()

    def _set_cursor_head(self, _):
        settings.set("cursor_source", "head"); self._refresh_checks()

    def _set_cursor_off(self, _):
        settings.set("cursor_source", "off"); self._refresh_checks()

    def _set_click_brow(self, _):
        settings.set("click_gesture", "brow"); self._refresh_checks()

    def _set_click_blink(self, _):
        settings.set("click_gesture", "blink"); self._refresh_checks()

    def _set_click_off(self, _):
        settings.set("click_gesture", "off"); self._refresh_checks()

    def _cycle_sens(self, _):
        steps = [0.3, 0.5, 0.7, 1.0, 1.4, 1.8]
        cur = float(settings.get("cursor_sensitivity") or 0.7)
        # Pick next step, wrap around.
        i = 0
        for j, s in enumerate(steps):
            if abs(s - cur) < 1e-3:
                i = j
                break
        nxt = steps[(i + 1) % len(steps)]
        settings.set("cursor_sensitivity", nxt)
        self._refresh_checks()

    def _about(self, _):
        rumps.alert(
            title="handsfree (menubar)",
            message=(
                "Finger → cursor. Brow raise → click.\n\n"
                "Settings live at:\n"
                "~/Library/Application Support/handsfree-menubar/"
                "settings.json\n\n"
                "Autostart: see launchagent/ in the repo."
            ),
        )

    def _quit(self, _):
        try:
            self.worker.stop()
        except Exception:
            pass
        rumps.quit_application()


def main():
    HandsfreeApp().run()


if __name__ == "__main__":
    sys.exit(main() or 0)
