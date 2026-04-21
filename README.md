# handsfree (menubar)

A tiny macOS menubar app that runs hand-to-cursor + brow-to-click at the
core of the OS. No always-on browser tab, no big UI — just a menubar
icon and a settings file on disk.

Sibling project to `~/dev/handsfree/` (which stays as-is). This one is
optimized for **always-on, low-power, persistent-settings** use.

## Why a new project

The original `handsfree` runs a full web UI at `localhost:8765` with
Canvas animations, MJPEG streaming, and two MediaPipe models at camera
FPS. Great for tinkering; expensive to leave running.

This version:

- **Menubar-only UI** (rumps). No browser tab required.
- **FPS-capped** detection (default 15, configurable).
- **Persistent settings** at `~/Library/Application Support/handsfree-menubar/settings.json`.
- **Only loads the models you use** (face model skipped if click is off
  and cursor source is finger; hand model skipped if cursor is head).
- **Autostarts on login** via a LaunchAgent (see `launchagent/`).

## File layout

```
handsfree-menubar/
├── app.py                    # rumps menubar app, entry point
├── worker.py                 # background vision thread
├── detection.py              # MediaPipe model loaders
├── camera.py                 # AVFoundation camera (ported from handsfree/)
├── actions.py                # CGEvent mouse move/click
├── settings.py               # JSON persistence
├── requirements.txt
├── setup.sh
└── launchagent/
    └── com.jackmielke.handsfree.plist
```

### Design notes

- **Settings are the source of truth.** Both the menubar UI and the
  worker read from `settings.get(...)`. Changing a menu item writes to
  disk immediately. Restart the process, the choices stick.
- **Camera stays warm when disabled.** The worker keeps `cap.read()`
  running even when `enabled=false`, so re-enabling is instant. If you
  want to cut power further, kill the app entirely.
- **Model loading is lazy.** `_ensure_models()` only instantiates what
  the current settings require. Flip click off + cursor to finger →
  face model never loads.
- **No web server.** If we want a richer settings panel later, add a
  SwiftUI window or a tiny local HTML that only opens on demand (not
  a persistent server).

## Install

```bash
cd ~/dev/handsfree-menubar
./setup.sh
source .venv/bin/activate
python3 app.py
```

First launch downloads the MediaPipe models (~11 MB) into
`~/Library/Application Support/handsfree-menubar/models/`.

macOS will prompt for **Camera** and **Accessibility** permission the
first time. Grant both to the Terminal (or, once bundled, to the
`.app`).

## Autostart on login

Copy the plist to `~/Library/LaunchAgents/` and load it:

```bash
cp launchagent/com.jackmielke.handsfree.plist ~/Library/LaunchAgents/
launchctl load -w ~/Library/LaunchAgents/com.jackmielke.handsfree.plist
```

To stop: `launchctl unload ~/Library/LaunchAgents/com.jackmielke.handsfree.plist`.
Logs land in `/tmp/handsfree-menubar.{out,err}.log`.

**Caveat:** camera + accessibility permissions are tied to the
executable. The first time launchd starts it you'll get a permission
prompt. If it's flaky, bundle into a `.app` with `py2app` — that's the
cleanest long-term fix.

## Roadmap

- [ ] Preferences window (SwiftUI or on-demand local HTML) for richer
      settings than the menubar can hold.
- [ ] `py2app` bundle so autostart doesn't depend on Terminal
      inheriting camera perms.
- [ ] Port the good gestures from `handsfree/`: prayer-hands dictation,
      swipe desktops.
- [ ] Custom audio triggers (record-your-own-sound calibration).
- [ ] Energy dashboard: show FPS + CPU in the menubar title.

## Minimum viable status

What works at v0:

- Menubar toggle on/off with a persistent setting.
- Finger → cursor with calibration on enable.
- Brow raise → click. Blink → click (alternate).
- Cursor sensitivity cycle via menubar.
- All choices save to JSON and survive restarts.

What's missing vs. the original `handsfree`:

- No music / jam mode.
- No dictation gesture.
- No scroll or swipe.
- No visual preview (intentional — that was the power hog).

These can be ported incrementally. The structure (worker.py /
settings.py split) is designed so each feature is an opt-in module.
