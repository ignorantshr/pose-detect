from __future__ import annotations

import json
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path

from pose_detect.detector import Landmarks
from pose_detect.config import PostureThresholds, get_user_data_dir


@dataclass
class PostureMetrics:
    """Raw posture metrics, all normalized by shoulder width for scale invariance."""
    neck_ratio: float       # (shoulder_mid_y - ear_mid_y) / shoulder_width
    nose_ratio: float       # (shoulder_mid_y - nose_y) / shoulder_width
    shoulder_tilt: float    # abs(left_shoulder_y - right_shoulder_y) / shoulder_width

    def format_line(self) -> str:
        return f"Nose: {self.nose_ratio:.2f} | Neck: {self.neck_ratio:.2f} | Tilt: {self.shoulder_tilt:.2f}"


@dataclass
class PostureResult:
    head_forward: bool
    shoulder_tilted: bool
    hunching: bool
    metrics: PostureMetrics

    @property
    def is_bad(self) -> bool:
        return self.head_forward or self.shoulder_tilted or self.hunching

    @property
    def summary(self) -> str:
        issues = []
        if self.head_forward:
            issues.append("头部前探")
        if self.shoulder_tilted:
            issues.append("肩膀倾斜")
        if self.hunching:
            issues.append("含胸驼背")
        return "、".join(issues) if issues else "良好"


@dataclass
class Calibration:
    """Baseline posture metrics collected during calibration."""
    neck_ratio: float = 0.0
    nose_ratio: float = 0.0
    shoulder_tilt: float = 0.0

    def save(self, path: Path | None = None) -> None:
        path = path or get_user_data_dir() / "calibration.json"
        path.write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, path: Path | None = None) -> Calibration | None:
        path = path or get_user_data_dir() / "calibration.json"
        try:
            data = json.loads(path.read_text())
            return cls(**data)
        except (FileNotFoundError, json.JSONDecodeError, TypeError, KeyError):
            return None


class PostureAnalyzer:
    """Analyzes posture with calibration support.

    Usage:
        analyzer = PostureAnalyzer(thresholds)
        # Calibration phase: feed frames until is_calibrated is True
        while not analyzer.is_calibrated:
            analyzer.feed_calibration(landmarks)
        # Detection phase
        result = analyzer.analyze(landmarks)
    """

    def __init__(
        self,
        thresholds: PostureThresholds,
        load_saved: bool = True,
    ) -> None:
        self._thresholds = thresholds
        self._calibration_target = thresholds.calibration_frames
        self._calibration_samples: list[PostureMetrics] = []
        self._baseline: Calibration | None = Calibration.load() if load_saved else None

    @property
    def is_calibrated(self) -> bool:
        return self._baseline is not None

    @property
    def calibration_progress(self) -> float:
        if self._baseline is not None:
            return 1.0
        return len(self._calibration_samples) / self._calibration_target

    @property
    def baseline(self) -> Calibration | None:
        return self._baseline

    def feed_calibration(self, landmarks: Landmarks) -> None:
        metrics = compute_metrics(landmarks)
        if metrics is None:
            return
        self._calibration_samples.append(metrics)
        if len(self._calibration_samples) >= self._calibration_target:
            self._finalize_calibration()

    def reset_calibration(self) -> None:
        self._calibration_samples.clear()
        self._baseline = None

    def analyze(self, landmarks: Landmarks) -> PostureResult | None:
        metrics = compute_metrics(landmarks)
        if metrics is None:
            return None

        if self._baseline is None:
            # Fallback: no calibration, use absolute thresholds
            return _analyze_absolute(metrics, self._thresholds)

        return _analyze_calibrated(metrics, self._baseline, self._thresholds)

    def _finalize_calibration(self) -> None:
        neck_vals = [s.neck_ratio for s in self._calibration_samples]
        nose_vals = [s.nose_ratio for s in self._calibration_samples]
        tilt_vals = [s.shoulder_tilt for s in self._calibration_samples]
        self._baseline = Calibration(
            neck_ratio=statistics.median(neck_vals),
            nose_ratio=statistics.median(nose_vals),
            shoulder_tilt=statistics.median(tilt_vals),
        )
        self._baseline.save()


def compute_metrics(landmarks: Landmarks) -> PostureMetrics | None:
    """Compute posture metrics from landmarks. Returns None if data is degenerate."""
    shoulder_width = abs(landmarks.left_shoulder[0] - landmarks.right_shoulder[0])
    if shoulder_width < 0.01:
        return None

    ear_mid_y = (landmarks.left_ear[1] + landmarks.right_ear[1]) / 2
    shoulder_mid_y = (landmarks.left_shoulder[1] + landmarks.right_shoulder[1]) / 2
    nose_y = landmarks.nose[1]

    neck_ratio = (shoulder_mid_y - ear_mid_y) / shoulder_width
    nose_ratio = (shoulder_mid_y - nose_y) / shoulder_width
    shoulder_tilt = abs(landmarks.left_shoulder[1] - landmarks.right_shoulder[1]) / shoulder_width

    return PostureMetrics(
        neck_ratio=neck_ratio,
        nose_ratio=nose_ratio,
        shoulder_tilt=shoulder_tilt,
    )


def _analyze_calibrated(
    metrics: PostureMetrics,
    baseline: Calibration,
    thresholds: PostureThresholds,
) -> PostureResult:
    """Detect bad posture by comparing current metrics to calibrated baseline."""
    # Head forward: nose drops toward shoulders relative to baseline
    head_forward = (
        baseline.nose_ratio > 0 and
        metrics.nose_ratio < baseline.nose_ratio * (1 - thresholds.head_forward_drop)
    )

    # Hunching: neck compresses relative to baseline
    hunching = (
        baseline.neck_ratio > 0 and
        metrics.neck_ratio < baseline.neck_ratio * (1 - thresholds.hunch_drop)
    )

    # Shoulder tilt: absolute deviation from baseline exceeds threshold
    shoulder_tilted = (
        metrics.shoulder_tilt > baseline.shoulder_tilt + thresholds.shoulder_tilt_delta
    )

    return PostureResult(
        head_forward=head_forward,
        shoulder_tilted=shoulder_tilted,
        hunching=hunching,
        metrics=metrics,
    )


def _analyze_absolute(
    metrics: PostureMetrics,
    thresholds: PostureThresholds,
) -> PostureResult:
    """Fallback: absolute threshold checks when no calibration is available."""
    return PostureResult(
        head_forward=metrics.nose_ratio < 0.5,
        shoulder_tilted=metrics.shoulder_tilt > thresholds.shoulder_tilt_delta,
        hunching=metrics.neck_ratio < 0.5,
        metrics=metrics,
    )
