from __future__ import annotations

import argparse
import os
import signal
import sys
from pathlib import Path

# Persistent matplotlib cache so font cache isn't rebuilt every launch
os.environ.setdefault("MPLCONFIGDIR", str(Path.home() / "Library" / "Caches" / "PostureDetection"))

# Suppress MediaPipe's noisy protobuf warnings (NORM_RECT without IMAGE_DIMENSIONS)
os.environ.setdefault("GLOG_minloglevel", "2")
import absl.logging  # noqa: E402
absl.logging.set_verbosity(absl.logging.ERROR)

import cv2  # noqa: E402

from pose_detect.alert import AlertManager
from pose_detect.capture import Camera
from pose_detect.config import APP_NAME, get_resource_dir, load_config
from pose_detect.detector import PoseDetector
from pose_detect.display import (
    draw_calibrating,
    draw_frame,
    get_active_screen_rect,
    make_app_icon,
    print_terminal_status,
)
from pose_detect.posture import PostureAnalyzer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real-time posture detection")
    parser.add_argument(
        "-c", "--config", type=Path, default=None, help="Path to config.toml"
    )
    return parser.parse_args()


_WIN_NAME = APP_NAME
_quit_requested = False
_app_delegate = None  # prevent GC of NSApplication delegate


def _handle_sigterm(*_: object) -> None:
    global _quit_requested
    _quit_requested = True


signal.signal(signal.SIGTERM, _handle_sigterm)


def _should_quit() -> bool:
    return _quit_requested or cv2.getWindowProperty(_WIN_NAME, cv2.WND_PROP_VISIBLE) < 1


def _setup_macos_app() -> None:
    """Set macOS Dock icon and register quit Apple Event handler via PyObjC."""
    try:
        from AppKit import NSApplication, NSAppleEventManager, NSImage
        from Foundation import NSObject

        # Use Apple Event handler instead of NSApplication delegate,
        # because OpenCV sets its own delegate and would overwrite ours.
        class QuitHandler(NSObject):
            def handleQuitEvent_withReplyEvent_(self, _event, _reply):
                global _quit_requested
                _quit_requested = True

        global _app_delegate
        _app_delegate = QuitHandler.alloc().init()

        ae_mgr = NSAppleEventManager.sharedAppleEventManager()
        ae_mgr.setEventHandler_andSelector_forEventClass_andEventID_(
            _app_delegate,
            b"handleQuitEvent:withReplyEvent:",
            int.from_bytes(b"aevt", "big"),  # kCoreEventClass
            int.from_bytes(b"quit", "big"),  # kAEQuitApplication
        )

        # Set Dock icon only in dev mode; .app bundle uses .icns from Info.plist
        if not getattr(sys, "frozen", False):
            app = NSApplication.sharedApplication()
            icon_path = get_resource_dir() / "resources" / "icon.icns"
            if icon_path.exists():
                icon = NSImage.alloc().initByReferencingFile_(str(icon_path))
                app.setApplicationIconImage_(icon)
    except ImportError:
        pass


def _print_baseline(label: str, analyzer: PostureAnalyzer) -> None:
    b = analyzer.baseline
    print(f"{label} Nose: {b.nose_ratio:.2f}, Neck: {b.neck_ratio:.2f}, Tilt: {b.shoulder_tilt:.2f}")


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    _setup_macos_app()

    detector = PoseDetector()
    analyzer = PostureAnalyzer(config.thresholds)
    alert_mgr = AlertManager(config.alert)

    interval = config.camera.detect_interval_ms

    win_w = config.camera.window_width
    win_h = config.camera.window_height

    with Camera(config.camera) as cam:
        cv2.namedWindow(_WIN_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(_WIN_NAME, win_w, win_h)
        screen = get_active_screen_rect()
        if screen is not None:
            sx, sy, sw, sh = screen
            win_x = sx + (sw - win_w) // 2
            win_y = sy + (sh - win_h) // 2
            cv2.moveWindow(_WIN_NAME, win_x, win_y)
        icon = make_app_icon()
        cv2.imshow(_WIN_NAME, icon)
        if analyzer.is_calibrated:
            _print_baseline("已加载校准数据 ->", analyzer)
        print("按 'q' 退出，'r' 重新校准。")
        while True:
            ok, frame = cam.read()
            if not ok:
                print("摄像头读取失败。", file=sys.stderr)
                break

            landmarks = detector.detect(frame)

            # Calibration phase
            if not analyzer.is_calibrated:
                if landmarks is not None:
                    analyzer.feed_calibration(landmarks)
                annotated = draw_calibrating(
                    frame, detector.last_pose_landmarks,
                    analyzer.calibration_progress,
                )
                cv2.imshow(_WIN_NAME, annotated)
                if analyzer.is_calibrated:
                    _print_baseline("\n校准完成！基线 ->", analyzer)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q") or _should_quit():
                    break
                continue

            # Detection phase
            multi_person = detector.pose_count > 1
            posture = None
            if landmarks is not None and not multi_person:
                posture = analyzer.analyze(landmarks)

            if not multi_person and posture is not None:
                alert_mgr.update(posture.is_bad, posture.summary)
            else:
                alert_mgr.update(False, "")

            annotated = draw_frame(
                frame,
                detector.last_pose_landmarks,
                landmarks,
                posture,
                alert_mgr.seconds_in_bad_posture,
                multi_person=multi_person,
            )
            cv2.imshow(_WIN_NAME, annotated)
            print_terminal_status(posture)

            # Wait for the configured interval before next detection
            key = cv2.waitKey(interval) & 0xFF
            if key == ord("q") or _should_quit():
                break
            elif key == ord("r"):
                analyzer.reset_calibration()
                print("\n重新校准中… 请坐直！")

    detector.close()
    cv2.destroyAllWindows()
    print("\n再见。")


if __name__ == "__main__":
    main()
