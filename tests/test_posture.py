from pose_detect.detector import Landmarks
from pose_detect.posture import (
    Calibration,
    PostureAnalyzer,
    PostureMetrics,
    PostureResult,
    compute_metrics,
    _analyze_calibrated,
    _analyze_absolute,
)
from pose_detect.config import PostureThresholds


def _make_landmarks(
    left_ear=(0.45, 0.20, 0.0, 0.99),
    right_ear=(0.55, 0.20, 0.0, 0.99),
    left_shoulder=(0.40, 0.35, 0.0, 0.99),
    right_shoulder=(0.60, 0.35, 0.0, 0.99),
    left_hip=(0.42, 0.65, 0.0, 0.99),
    right_hip=(0.58, 0.65, 0.0, 0.99),
    nose=(0.50, 0.15, 0.0, 0.99),
) -> Landmarks:
    return Landmarks(
        left_ear=left_ear,
        right_ear=right_ear,
        left_shoulder=left_shoulder,
        right_shoulder=right_shoulder,
        left_hip=left_hip,
        right_hip=right_hip,
        nose=nose,
    )


def test_compute_metrics_good_posture():
    lm = _make_landmarks()
    m = compute_metrics(lm)
    assert m is not None
    # shoulder_width = 0.20
    # neck_ratio = (0.35 - 0.20) / 0.20 = 0.75
    assert abs(m.neck_ratio - 0.75) < 0.01
    # nose_ratio = (0.35 - 0.15) / 0.20 = 1.0
    assert abs(m.nose_ratio - 1.0) < 0.01
    # shoulder_tilt = 0.0
    assert abs(m.shoulder_tilt) < 0.01


def test_compute_metrics_degenerate():
    lm = _make_landmarks(
        left_shoulder=(0.50, 0.35, 0.0, 0.99),
        right_shoulder=(0.50, 0.35, 0.0, 0.99),
    )
    assert compute_metrics(lm) is None


def test_calibrated_good_posture():
    baseline = Calibration(neck_ratio=0.75, nose_ratio=1.0, shoulder_tilt=0.02)
    metrics = PostureMetrics(neck_ratio=0.73, nose_ratio=0.95, shoulder_tilt=0.03)
    thresholds = PostureThresholds()
    result = _analyze_calibrated(metrics, baseline, thresholds)
    assert not result.is_bad


def test_calibrated_head_forward():
    baseline = Calibration(neck_ratio=0.75, nose_ratio=1.0, shoulder_tilt=0.02)
    # nose_ratio drops from 1.0 to 0.6 -> 40% drop, exceeds 20% threshold
    metrics = PostureMetrics(neck_ratio=0.70, nose_ratio=0.6, shoulder_tilt=0.03)
    thresholds = PostureThresholds()
    result = _analyze_calibrated(metrics, baseline, thresholds)
    assert result.head_forward
    assert "头部前探" in result.summary


def test_calibrated_hunching():
    baseline = Calibration(neck_ratio=0.75, nose_ratio=1.0, shoulder_tilt=0.02)
    # neck_ratio drops from 0.75 to 0.5 -> 33% drop, exceeds 20% threshold
    metrics = PostureMetrics(neck_ratio=0.5, nose_ratio=0.85, shoulder_tilt=0.03)
    thresholds = PostureThresholds()
    result = _analyze_calibrated(metrics, baseline, thresholds)
    assert result.hunching
    assert "含胸驼背" in result.summary


def test_calibrated_shoulder_tilt():
    baseline = Calibration(neck_ratio=0.75, nose_ratio=1.0, shoulder_tilt=0.02)
    # tilt delta = 0.25 - 0.02 = 0.23 > 0.15 threshold
    metrics = PostureMetrics(neck_ratio=0.73, nose_ratio=0.95, shoulder_tilt=0.25)
    thresholds = PostureThresholds()
    result = _analyze_calibrated(metrics, baseline, thresholds)
    assert result.shoulder_tilted
    assert "肩膀倾斜" in result.summary


def test_analyzer_calibration_flow():
    thresholds = PostureThresholds(calibration_frames=5)
    analyzer = PostureAnalyzer(thresholds, load_saved=False)
    lm = _make_landmarks()

    assert not analyzer.is_calibrated
    for _ in range(5):
        analyzer.feed_calibration(lm)
    assert analyzer.is_calibrated
    assert analyzer.baseline is not None
    assert abs(analyzer.baseline.neck_ratio - 0.75) < 0.01


def test_analyzer_reset():
    thresholds = PostureThresholds(calibration_frames=3)
    analyzer = PostureAnalyzer(thresholds, load_saved=False)
    lm = _make_landmarks()

    for _ in range(3):
        analyzer.feed_calibration(lm)
    assert analyzer.is_calibrated

    analyzer.reset_calibration()
    assert not analyzer.is_calibrated


def test_posture_result_summary():
    m = PostureMetrics(neck_ratio=0.5, nose_ratio=0.6, shoulder_tilt=0.25)
    r = PostureResult(head_forward=True, shoulder_tilted=False, hunching=True, metrics=m)
    assert r.is_bad
    assert r.summary == "头部前探、含胸驼背"


def test_absolute_fallback_good():
    metrics = PostureMetrics(neck_ratio=0.8, nose_ratio=0.9, shoulder_tilt=0.05)
    thresholds = PostureThresholds()
    result = _analyze_absolute(metrics, thresholds)
    assert not result.is_bad


def test_absolute_fallback_bad():
    metrics = PostureMetrics(neck_ratio=0.3, nose_ratio=0.3, shoulder_tilt=0.25)
    thresholds = PostureThresholds()
    result = _analyze_absolute(metrics, thresholds)
    assert result.head_forward
    assert result.hunching
    assert result.shoulder_tilted
