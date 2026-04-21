"""Mouse + keyboard synthesis via Quartz CGEvent.

Thin wrapper so the worker loop doesn't import pyautogui (which drags in
Xlib/Tk on import). CGEvent is faster and lower-overhead.
"""
from __future__ import annotations

import Quartz
from AppKit import NSScreen


def screen_size() -> tuple[int, int]:
    f = NSScreen.mainScreen().frame()
    return int(f.size.width), int(f.size.height)


def move_to(x: float, y: float) -> None:
    evt = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventMouseMoved,
        (float(x), float(y)), Quartz.kCGMouseButtonLeft,
    )
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, evt)


def left_click(x: float, y: float) -> None:
    down = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventLeftMouseDown,
        (float(x), float(y)), Quartz.kCGMouseButtonLeft,
    )
    up = Quartz.CGEventCreateMouseEvent(
        None, Quartz.kCGEventLeftMouseUp,
        (float(x), float(y)), Quartz.kCGMouseButtonLeft,
    )
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)
