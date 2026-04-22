from __future__ import annotations

import math
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from mediapipe.tasks.python.vision import PoseLandmarksConnections
from mediapipe.tasks.python.vision.drawing_utils import DrawingSpec, draw_landmarks

from pose_detect.detector import Landmarks
from pose_detect.posture import PostureResult

_GREEN = (0, 200, 0)
_RED = (0, 0, 220)
_WHITE = (255, 255, 255)
_YELLOW = (0, 220, 220)
_LIGHT_GREEN = (144, 238, 144)

_POSE_CONNECTIONS = PoseLandmarksConnections.POSE_LANDMARKS
_LANDMARK_SPEC = DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=2)
_CONNECTION_SPEC = DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2)

_FONT_CANDIDATES = [
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]
_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}
_FONT_PATH: str | None = None


def _find_font() -> str | None:
    global _FONT_PATH
    if _FONT_PATH is not None:
        return _FONT_PATH
    for path in _FONT_CANDIDATES:
        try:
            ImageFont.truetype(path, 12)
            _FONT_PATH = path
            return path
        except OSError:
            continue
    return None


def _get_font(size: int) -> ImageFont.FreeTypeFont:
    if size not in _FONT_CACHE:
        path = _find_font()
        if path:
            _FONT_CACHE[size] = ImageFont.truetype(path, size)
        else:
            _FONT_CACHE[size] = ImageFont.load_default()
    return _FONT_CACHE[size]


def _put_text(
    frame: cv2.typing.MatLike,
    text: str,
    pos: tuple[int, int],
    font_size: int,
    color: tuple[int, int, int],
) -> None:
    """Draw text (including CJK) onto an OpenCV frame via PIL."""
    pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    # BGR -> RGB for PIL
    rgb_color = (color[2], color[1], color[0])
    draw.text(pos, text, font=_get_font(font_size), fill=rgb_color)
    frame[:] = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)


def make_app_icon(size: int = 64) -> cv2.typing.MatLike:
    """Generate a simple posture icon using cv2 drawing primitives."""
    icon = np.zeros((size, size, 3), dtype=np.uint8)
    # Dark teal background
    icon[:] = (80, 80, 30)

    cx = size // 2
    s = size / 64.0  # scale factor

    # Head
    cv2.circle(icon, (cx, int(12 * s)), int(7 * s), _GREEN, -1)
    # Neck
    cv2.line(icon, (cx, int(19 * s)), (cx, int(26 * s)), _GREEN, max(1, int(2 * s)))
    # Shoulders
    cv2.line(icon, (int(16 * s), int(28 * s)), (int(48 * s), int(28 * s)), _GREEN, max(1, int(2 * s)))
    # Spine
    cv2.line(icon, (cx, int(26 * s)), (cx, int(48 * s)), _GREEN, max(1, int(2 * s)))
    # Seat
    cv2.line(icon, (int(20 * s), int(48 * s)), (int(44 * s), int(48 * s)), _GREEN, max(1, int(2 * s)))
    # Legs
    cv2.line(icon, (int(24 * s), int(48 * s)), (int(20 * s), int(58 * s)), _GREEN, max(1, int(2 * s)))
    cv2.line(icon, (int(40 * s), int(48 * s)), (int(44 * s), int(58 * s)), _GREEN, max(1, int(2 * s)))

    return icon


def get_active_screen_rect() -> tuple[int, int, int, int] | None:
    """Return (x, y, w, h) of the screen containing the mouse cursor.

    Coordinates use top-left origin (suitable for cv2.moveWindow).
    Returns None if detection fails.
    """
    script = '''\
use framework "AppKit"
set mousePos to current application's NSEvent's mouseLocation()
set mx to mousePos's x as real
set my to mousePos's y as real
set allScreens to current application's NSScreen's screens()
set mainH to ((item 1 of allScreens)'s frame()'s |size|'s height) as real

repeat with scr in allScreens
    set f to scr's frame()
    set sx to (f's origin's x) as real
    set sy to (f's origin's y) as real
    set sw to (f's |size|'s width) as real
    set sh to (f's |size|'s height) as real
    if mx >= sx and mx < (sx + sw) and my >= sy and my < (sy + sh) then
        set cvY to (mainH - sy - sh) as integer
        return ((sx as integer) as text) & "," & (cvY as text) & "," & ((sw as integer) as text) & "," & ((sh as integer) as text)
    end if
end repeat
return "0,0,0,0"
'''
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True, timeout=3,
        )
        parts = result.stdout.strip().split(",")
        if len(parts) == 4:
            x, y, w, h = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
            if w > 0 and h > 0:
                return x, y, w, h
    except Exception:
        pass
    return None


def _draw_dashed_line(
    frame: cv2.typing.MatLike,
    pt1: tuple[int, int],
    pt2: tuple[int, int],
    color: tuple[int, int, int],
    thickness: int = 2,
    dash_len: int = 10,
    gap_len: int = 8,
) -> None:
    x1, y1 = pt1
    x2, y2 = pt2
    dx = x2 - x1
    dy = y2 - y1
    dist = max(1, int(math.hypot(dx, dy)))
    ux, uy = dx / dist, dy / dist
    step = dash_len + gap_len
    for i in range(0, dist, step):
        e = min(i + dash_len, dist)
        sp = (int(x1 + ux * i), int(y1 + uy * i))
        ep = (int(x1 + ux * e), int(y1 + uy * e))
        cv2.line(frame, sp, ep, color, thickness)


def _pick_display_side(landmarks: Landmarks) -> str:
    left_vis = min(landmarks.left_ear[3], landmarks.left_shoulder[3])
    right_vis = min(landmarks.right_ear[3], landmarks.right_shoulder[3])
    return "left" if left_vis >= right_vis else "right"


def _draw_posture_reference(
    frame: cv2.typing.MatLike,
    landmarks: Landmarks,
    is_bad: bool,
) -> None:
    h, w = frame.shape[:2]
    side = _pick_display_side(landmarks)
    if side == "left":
        ear, shoulder = landmarks.left_ear, landmarks.left_shoulder
    else:
        ear, shoulder = landmarks.right_ear, landmarks.right_shoulder

    ear_px = (int(ear[0] * w), int(ear[1] * h))
    shoulder_px = (int(shoulder[0] * w), int(shoulder[1] * h))

    neck_len = shoulder_px[1] - ear_px[1]
    ref_top = (shoulder_px[0], ear_px[1])
    ref_bot = (shoulder_px[0], shoulder_px[1] + neck_len)

    _draw_dashed_line(frame, ref_top, ref_bot, _LIGHT_GREEN, thickness=2)

    actual_color = _RED if is_bad else _GREEN
    cv2.line(frame, ear_px, shoulder_px, actual_color, 3)
    ext_bot = (shoulder_px[0], shoulder_px[1] + neck_len)
    cv2.line(frame, shoulder_px, ext_bot, actual_color, 3)

    for pt in (ear_px, shoulder_px):
        cv2.circle(frame, pt, 5, actual_color, -1)
        cv2.circle(frame, pt, 5, _WHITE, 1)


def draw_calibrating(
    frame: cv2.typing.MatLike,
    pose_landmarks: list | None,
    progress: float,
) -> cv2.typing.MatLike:
    """Draw frame during calibration phase."""
    if pose_landmarks is not None:
        draw_landmarks(
            frame, pose_landmarks, _POSE_CONNECTIONS,
            _LANDMARK_SPEC, _CONNECTION_SPEC,
        )

    h, w = frame.shape[:2]
    bar_h = 60

    # Yellow status bar
    cv2.rectangle(frame, (0, 0), (w, bar_h), _YELLOW, -1)
    pct = int(progress * 100)
    _put_text(frame, f"校准中… 请坐直！({pct}%)", (10, 12), 28, (0, 0, 0))

    # Progress bar
    bar_y = h - 30
    bar_margin = 40
    bar_width = w - bar_margin * 2
    cv2.rectangle(frame, (bar_margin, bar_y), (bar_margin + bar_width, bar_y + 16), (80, 80, 80), -1)
    fill_w = int(bar_width * progress)
    cv2.rectangle(frame, (bar_margin, bar_y), (bar_margin + fill_w, bar_y + 16), _GREEN, -1)

    return frame


def draw_frame(
    frame: cv2.typing.MatLike,
    pose_landmarks: list | None,
    landmarks: Landmarks | None,
    posture: PostureResult | None,
    bad_posture_seconds: float,
    multi_person: bool = False,
) -> cv2.typing.MatLike:
    # Draw skeleton
    if pose_landmarks is not None:
        draw_landmarks(
            frame, pose_landmarks, _POSE_CONNECTIONS,
            _LANDMARK_SPEC, _CONNECTION_SPEC,
        )

    # Draw posture reference lines
    if landmarks is not None and posture is not None:
        _draw_posture_reference(frame, landmarks, posture.is_bad)

    # Status bar
    h, w = frame.shape[:2]
    bar_h = 60

    if multi_person:
        color = _YELLOW
        text = "检测到多人 - 提醒已暂停"
    elif posture is None:
        color = (128, 128, 128)
        text = "未检测到人体"
    elif posture.is_bad:
        color = _RED
        text = f"{posture.summary}（{bad_posture_seconds:.1f}s）"
    else:
        color = _GREEN
        text = "姿态良好"

    cv2.rectangle(frame, (0, 0), (w, bar_h), color, -1)
    _put_text(frame, text, (10, 12), 28, _WHITE)

    if posture is not None:
        _put_text(frame, posture.metrics.format_line(), (10, h - 28), 16, _WHITE)

    return frame


def print_terminal_status(posture: PostureResult | None) -> None:
    if posture is None:
        line = "[--] 未检测到人体"
    else:
        tag = f"[{posture.summary}]" if posture.is_bad else "[良好]"
        line = f"{tag} {posture.metrics.format_line()}"
    sys.stdout.write(f"\r{line:<100}")
    sys.stdout.flush()
