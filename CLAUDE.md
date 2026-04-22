# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run the app (dev mode)
uv run pose-detect

# Run tests
uv run pytest tests/ -v

# Build macOS .app and package as DMG
bash scripts/build_dmg.sh

# Build .app only
uv run pyinstaller posture_detection.spec --noconfirm
xattr -cr "dist/坐如弓.app"

# Regenerate app icon from scripts/gen_icon.py
uv run python scripts/gen_icon.py
```

## Architecture

Real-time posture detection app for macOS. Captures webcam frames, detects body landmarks with MediaPipe, analyzes posture against a calibrated baseline, and alerts on bad posture.

### Main loop (main.py)

Two phases: **calibration** (collects ~60 frames of good posture as baseline) then **detection** (compares each frame against baseline). The loop runs at configurable intervals (default 500ms). Pressing `q` or closing the window or Dock-quitting all exit cleanly.

### Posture analysis (posture.py)

Three metrics, all normalized by shoulder width for scale invariance:
- `nose_ratio` — nose-to-shoulder distance (detects head forward)
- `neck_ratio` — ear-to-shoulder distance (detects hunching)
- `shoulder_tilt` — left/right shoulder Y difference (detects tilt)

`PostureAnalyzer` has a calibration phase that records baseline medians, then detection compares current metrics as percentage drops from baseline. Calibration persists to `calibration.json`.

### Resource paths (config.py)

`get_resource_dir()` returns the project root in dev mode and `sys._MEIPASS` in PyInstaller .app mode. Used for locating `pose_landmarker_lite.task` and bundled `config.toml`.

`get_user_data_dir()` returns `~/Library/Application Support/坐如弓/`. User-writable config and calibration data live here. On first launch, the bundled `config.toml` is auto-copied to this directory.

`APP_NAME` is defined once in `config.py` — the single source of truth for the app name. The PyInstaller spec has its own `APP_NAME` variable since it can't import from the package.

### Display (display.py)

Uses PIL (not cv2.putText) for text rendering to support Chinese characters. Font discovery tries multiple macOS system fonts with fallback. `_put_text()` converts between OpenCV BGR and PIL RGB on each call.

### macOS integration (main.py, alert.py)

- Dock quit: registers `kAEQuitApplication` Apple Event handler via `NSAppleEventManager` (not NSApplication delegate, because OpenCV overwrites the delegate)
- Notifications: `NSUserNotification` via PyObjC, falls back to `osascript`
- Dock icon: `.icns` from Info.plist in .app mode; programmatic `.icns` load in dev mode
- Multi-monitor: `get_active_screen_rect()` calls AppleScript to find the screen with the mouse cursor

## Key conventions

- All user-facing text is in Chinese
- `config.toml` holds user-tunable thresholds; `PostureThresholds` dataclass defaults serve as fallback
- Multi-person detection (num_poses=2) suppresses alerts when >1 person visible
- The model file `pose_landmarker_lite.task` is gitignored; download from MediaPipe's model hub
