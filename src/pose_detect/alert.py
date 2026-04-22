from __future__ import annotations

import subprocess
import time

from pose_detect.config import APP_NAME, AlertConfig


class AlertManager:
    def __init__(self, config: AlertConfig) -> None:
        self._config = config
        self._bad_posture_start: float | None = None
        self._last_alert_time: float = 0.0

    def update(self, is_bad_posture: bool, summary: str) -> None:
        now = time.monotonic()
        if not is_bad_posture:
            self._bad_posture_start = None
            return

        if self._bad_posture_start is None:
            self._bad_posture_start = now

        sustained = now - self._bad_posture_start
        if sustained >= self._config.sustain_seconds:
            if now - self._last_alert_time >= self._config.cooldown_seconds:
                self._fire_alert(summary)
                self._last_alert_time = now

    def _fire_alert(self, summary: str) -> None:
        if self._config.sound_enabled:
            self._play_sound()
        if self._config.notification_enabled:
            self._send_notification(summary)

    def _play_sound(self) -> None:
        sound_path = f"/System/Library/Sounds/{self._config.sound_name}.aiff"
        subprocess.Popen(
            ["afplay", sound_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _send_notification(self, message: str) -> None:
        try:
            from Foundation import NSUserNotification, NSUserNotificationCenter

            notification = NSUserNotification.alloc().init()
            notification.setTitle_(APP_NAME)
            notification.setInformativeText_(message)
            center = NSUserNotificationCenter.defaultUserNotificationCenter()
            center.deliverNotification_(notification)
        except (ImportError, AttributeError):
            # Fallback for systems where PyObjC or NSUserNotification is unavailable
            safe_msg = message.replace('"', '\\"')
            script = f'display notification "{safe_msg}" with title "{APP_NAME}"'
            subprocess.Popen(
                ["osascript", "-e", script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    @property
    def seconds_in_bad_posture(self) -> float:
        if self._bad_posture_start is None:
            return 0.0
        return time.monotonic() - self._bad_posture_start
