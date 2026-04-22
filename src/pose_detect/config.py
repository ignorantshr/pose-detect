from __future__ import annotations

import shutil
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


APP_NAME = "坐如弓"

_USER_CONFIG_DIR = Path.home() / "Library" / "Application Support" / APP_NAME


def get_user_data_dir() -> Path:
    """Return the user-writable data directory, creating it if needed."""
    _USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    return _USER_CONFIG_DIR


def get_resource_dir() -> Path:
    """Return the directory containing bundled resources.

    In dev mode: project root (two levels up from this file via src/pose_detect/).
    In PyInstaller .app mode: sys._MEIPASS (temp dir with extracted resources).
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent.parent


@dataclass
class CameraConfig:
    index: int = 0
    window_width: int = 640
    window_height: int = 480
    detect_interval_ms: int = 200


@dataclass
class PostureThresholds:
    # Head forward: nose_ratio drops by this fraction from baseline -> bad
    head_forward_drop: float = 0.20
    # Hunching: neck_ratio drops by this fraction from baseline -> bad
    hunch_drop: float = 0.20
    # Shoulder tilt: absolute delta from baseline (normalized by shoulder width)
    shoulder_tilt_delta: float = 0.15
    # Calibration frame count
    calibration_frames: int = 60


@dataclass
class AlertConfig:
    sustain_seconds: float = 3.0
    cooldown_seconds: float = 30.0
    sound_enabled: bool = True
    sound_name: str = "Funk"
    notification_enabled: bool = True


@dataclass
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    thresholds: PostureThresholds = field(default_factory=PostureThresholds)
    alert: AlertConfig = field(default_factory=AlertConfig)


def _ensure_user_config() -> Path:
    """Return user config path, copying bundled default on first run."""
    user_cfg = get_user_data_dir() / "config.toml"
    if not user_cfg.exists():
        bundled = get_resource_dir() / "config.toml"
        if bundled.exists():
            shutil.copy2(bundled, user_cfg)
    return user_cfg


def load_config(path: Path | None = None) -> AppConfig:
    if path is None:
        path = _ensure_user_config()
    if not path.exists():
        return AppConfig()

    with open(path, "rb") as f:
        data = tomllib.load(f)

    camera = CameraConfig(**data.get("camera", {}))
    thresholds = PostureThresholds(**data.get("thresholds", {}))
    alert = AlertConfig(**data.get("alert", {}))
    return AppConfig(camera=camera, thresholds=thresholds, alert=alert)
