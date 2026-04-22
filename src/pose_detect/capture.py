from __future__ import annotations

import cv2

from pose_detect.config import CameraConfig


class Camera:
    def __init__(self, config: CameraConfig) -> None:
        self._cap = cv2.VideoCapture(config.index)

    def read(self) -> tuple[bool, cv2.typing.MatLike]:
        return self._cap.read()

    def release(self) -> None:
        self._cap.release()

    def __enter__(self) -> Camera:
        return self

    def __exit__(self, *args: object) -> None:
        self.release()
