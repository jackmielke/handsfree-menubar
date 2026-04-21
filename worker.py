"""Vision worker thread.

Owns the camera + MediaPipe models. Runs in a background thread started
by the menubar app. Respects settings: FPS cap, cursor source, click
gesture, on/off. No UI — this is the engine.

Power targets:
- Cap detection at `target_fps` (default 15).
- Only load the models actually needed (hand if cursor_source=finger,
  face if cursor_source=head OR click_gesture != off).
- Drop frames when the master toggle is off; the camera still runs so
  there's no warm-up cost when you re-enable.
"""
from __future__ import annotations

import threading
import time
from typing import Optional

import cv2

import actions
import detection
import settings
from camera import Camera

CALIB_SECONDS = 1.2
CLICK_COOLDOWN_S = 0.6
BROW_THRESHOLD = 0.55
BLINK_THRESHOLD = 0.5
DEAD_ZONE = 0.01  # in normalized image coords


def _blend(bs, name: str) -> float:
    for b in bs:
        if b.category_name == name:
            return float(b.score)
    return 0.0


class Worker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True, name="handsfree-worker")
        self._stop = threading.Event()
        self._cam: Optional[Camera] = None
        self._face = None
        self._hand = None
        self._t0 = time.time()
        self._finger_center: Optional[tuple[float, float]] = None
        self._calib_start: Optional[float] = None
        self._last_click_at = 0.0
        self._brow_armed = True
        self._blink_armed = True

    def stop(self):
        self._stop.set()

    def run(self):
        try:
            self._cam = Camera(name_hint=settings.get("camera_name_hint"))
        except Exception as e:
            print(f"[worker] camera open failed: {e}", flush=True)
            return
        print(f"[worker] camera: {self._cam.name}", flush=True)

        # Wait for first frame.
        for _ in range(50):
            ok, _ = self._cam.read()
            if ok:
                break
            time.sleep(0.1)

        while not self._stop.is_set():
            loop_start = time.time()
            target_fps = max(5, int(settings.get("target_fps") or 15))
            period = 1.0 / target_fps

            try:
                self._tick()
            except Exception as e:
                print(f"[worker] tick err: {e}", flush=True)

            elapsed = time.time() - loop_start
            sleep_for = max(0.0, period - elapsed)
            if sleep_for:
                time.sleep(sleep_for)

        try:
            self._cam.release()
        except Exception:
            pass

    def _need_face(self) -> bool:
        return (
            settings.get("click_gesture") != "off"
            or settings.get("cursor_source") == "head"
        )

    def _need_hand(self) -> bool:
        return settings.get("cursor_source") == "finger"

    def _ensure_models(self):
        if self._need_face() and self._face is None:
            self._face = detection.load_face()
        if self._need_hand() and self._hand is None:
            self._hand = detection.load_hand()

    def _tick(self):
        enabled = bool(settings.get("enabled"))
        if not enabled:
            # Keep camera warm so re-enable is instant, but skip detection.
            self._cam.read()
            self._calib_start = None
            return

        self._ensure_models()

        ok, frame = self._cam.read()
        if not ok or frame is None:
            return

        frame = cv2.flip(frame, 1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = detection.to_mp_image(rgb)
        ts_ms = int((time.time() - self._t0) * 1000)

        hand_res = None
        face_res = None
        if self._hand is not None and self._need_hand():
            hand_res = self._hand.detect_for_video(mp_img, ts_ms)
        if self._face is not None and self._need_face():
            face_res = self._face.detect_for_video(mp_img, ts_ms)

        self._handle_cursor(hand_res, face_res)
        self._handle_click(face_res)

    def _handle_cursor(self, hand_res, face_res):
        src = settings.get("cursor_source")
        if src == "off":
            return
        if src == "finger" and hand_res and hand_res.hand_landmarks:
            lms = hand_res.hand_landmarks[0]
            # Index-fingertip = landmark 8. Normalized 0..1.
            fx, fy = float(lms[8].x), float(lms[8].y)
            self._move_from_normalized(fx, fy)

    def _move_from_normalized(self, fx: float, fy: float):
        now = time.time()
        if self._calib_start is None:
            self._calib_start = now
            self._finger_center = (fx, fy)
            return
        # Ease in center during calibration window.
        if now - self._calib_start < CALIB_SECONDS:
            cx, cy = self._finger_center
            self._finger_center = (
                cx * 0.9 + fx * 0.1, cy * 0.9 + fy * 0.1,
            )
            return

        cx, cy = self._finger_center
        dx = fx - cx
        dy = fy - cy
        if abs(dx) < DEAD_ZONE:
            dx = 0.0
        if abs(dy) < DEAD_ZONE:
            dy = 0.0

        sens = float(settings.get("cursor_sensitivity") or 0.7)
        # Map normalized delta to screen coords with sensitivity.
        w, h = actions.screen_size()
        # Scale: 0.2 of image = full width at sens=1.0.
        tx = w / 2 + dx * w * sens * 3.0
        ty = h / 2 + dy * h * sens * 3.0
        tx = max(2.0, min(w - 2.0, tx))
        ty = max(2.0, min(h - 2.0, ty))
        actions.move_to(tx, ty)

    def _handle_click(self, face_res):
        if face_res is None or not face_res.face_blendshapes:
            return
        gesture = settings.get("click_gesture")
        if gesture == "off":
            return
        bs = face_res.face_blendshapes[0]
        now = time.time()
        if now - self._last_click_at < CLICK_COOLDOWN_S:
            return

        fired = False
        if gesture == "brow":
            val = max(
                _blend(bs, "browInnerUp"),
                _blend(bs, "browOuterUpLeft"),
                _blend(bs, "browOuterUpRight"),
            )
            if val > BROW_THRESHOLD and self._brow_armed:
                fired = True
                self._brow_armed = False
            elif val < BROW_THRESHOLD * 0.5:
                self._brow_armed = True
        elif gesture == "blink":
            val = max(_blend(bs, "eyeBlinkLeft"), _blend(bs, "eyeBlinkRight"))
            if val > BLINK_THRESHOLD and self._blink_armed:
                fired = True
                self._blink_armed = False
            elif val < BLINK_THRESHOLD * 0.5:
                self._blink_armed = True

        if fired:
            w, h = actions.screen_size()
            # Click at current cursor position — CGEvent picks it up.
            import Quartz
            pt = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
            actions.left_click(pt.x, pt.y)
            self._last_click_at = now
            print(f"[worker] click ({gesture})", flush=True)
