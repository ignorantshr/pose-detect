from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import (
    PoseLandmark,
    PoseLandmarker,
    PoseLandmarkerOptions,
    RunningMode,
)

from pose_detect.config import get_resource_dir


@dataclass
class Landmarks:
    left_ear: tuple[float, float, float, float]
    right_ear: tuple[float, float, float, float]
    left_shoulder: tuple[float, float, float, float]
    right_shoulder: tuple[float, float, float, float]
    left_hip: tuple[float, float, float, float]
    right_hip: tuple[float, float, float, float]
    nose: tuple[float, float, float, float]


_LANDMARK_MAP = {
    "nose": PoseLandmark.NOSE,
    "left_ear": PoseLandmark.LEFT_EAR,
    "right_ear": PoseLandmark.RIGHT_EAR,
    "left_shoulder": PoseLandmark.LEFT_SHOULDER,
    "right_shoulder": PoseLandmark.RIGHT_SHOULDER,
    "left_hip": PoseLandmark.LEFT_HIP,
    "right_hip": PoseLandmark.RIGHT_HIP,
}

class PoseDetector:
    def __init__(
        self,
        model_path: Path | None = None,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        if model_path is None:
            model_path = get_resource_dir() / "pose_landmarker_lite.task"

        options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path)),
            running_mode=RunningMode.VIDEO,
            num_poses=2,
            min_pose_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._landmarker = PoseLandmarker.create_from_options(options)
        self._start_time = time.monotonic()
        self.last_pose_landmarks: list | None = None
        self.pose_count: int = 0

    def detect(self, frame: cv2.typing.MatLike) -> Landmarks | None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        timestamp_ms = int((time.monotonic() - self._start_time) * 1000)
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        self.pose_count = len(result.pose_landmarks)

        if not result.pose_landmarks:
            self.last_pose_landmarks = None
            return None

        lm_list = result.pose_landmarks[0]  # first person
        self.last_pose_landmarks = lm_list

        extracted = {}
        for name, idx in _LANDMARK_MAP.items():
            p = lm_list[idx.value]
            extracted[name] = (p.x, p.y, p.z, p.visibility)

        return Landmarks(**extracted)

    def close(self) -> None:
        self._landmarker.close()
