"""Generate application icon for 坐如弓.

Produces resources/icon.png (1024x1024) and resources/icon.icns.

macOS icon guidelines: 1024x1024 canvas, content within ~824x824 centered area.
The OS applies its own rounded-rect mask and drop shadow.
"""

from pathlib import Path

import cv2
import numpy as np

RESOURCES = Path(__file__).resolve().parent.parent / "resources"
SIZE = 1024
# Content area: ~80% of canvas, centered with ~10% margin each side
MARGIN = int(SIZE * 0.10)
CONTENT_SIZE = SIZE - 2 * MARGIN
CORNER_RADIUS = int(CONTENT_SIZE * 0.22)  # Apple's standard ~22% corner radius


def _draw_rounded_rect_mask(size: int, margin: int, radius: int) -> np.ndarray:
    """Create a mask for a rounded rectangle centered in the canvas."""
    mask = np.zeros((size, size), dtype=np.uint8)
    x0, y0 = margin, margin
    x1, y1 = size - margin, size - margin
    r = radius
    # Fill center cross
    cv2.rectangle(mask, (x0 + r, y0), (x1 - r, y1), 255, -1)
    cv2.rectangle(mask, (x0, y0 + r), (x1, y1 - r), 255, -1)
    # Fill corners
    cv2.circle(mask, (x0 + r, y0 + r), r, 255, -1)
    cv2.circle(mask, (x1 - r, y0 + r), r, 255, -1)
    cv2.circle(mask, (x0 + r, y1 - r), r, 255, -1)
    cv2.circle(mask, (x1 - r, y1 - r), r, 255, -1)
    return mask


def draw_icon() -> np.ndarray:
    img = np.zeros((SIZE, SIZE, 4), dtype=np.uint8)

    # Dark background within the rounded rect area
    bg = (50, 45, 45)  # BGR
    cv2.rectangle(img, (0, 0), (SIZE, SIZE), (*bg, 255), -1)

    # Apply rounded rect mask for alpha — transparent outside the icon shape
    mask = _draw_rounded_rect_mask(SIZE, MARGIN, CORNER_RADIUS)
    img[:, :, 3] = mask

    # Scale factor: content is drawn on a 64-unit grid, mapped to the content area
    s = CONTENT_SIZE / 64.0
    # Offset to center content within the margin
    ox, oy = MARGIN, MARGIN

    def p(x: float, y: float) -> tuple[int, int]:
        return (int(ox + x * s), int(oy + y * s))

    green = (100, 220, 80, 255)
    white_a = (200, 200, 200, 220)
    thick = max(1, int(3.5 * s))
    thin = max(1, int(2 * s))

    # --- Good posture figure (left side) ---
    cv2.circle(img, p(22, 14), int(5 * s), green, -1)
    cv2.line(img, p(22, 19), p(22, 38), green, thick)
    cv2.line(img, p(14, 22), p(30, 22), green, thick)
    cv2.line(img, p(14, 22), p(12, 30), green, thin)
    cv2.line(img, p(30, 22), p(32, 30), green, thin)
    cv2.line(img, p(17, 38), p(27, 38), green, thick)
    cv2.line(img, p(17, 38), p(14, 48), green, thin)
    cv2.line(img, p(27, 38), p(30, 48), green, thin)
    cv2.line(img, p(14, 52), p(20, 57), green, thick)
    cv2.line(img, p(20, 57), p(30, 49), green, thick)

    # --- Bad posture figure (right side, dimmed) ---
    red = (80, 80, 180, 200)
    cv2.circle(img, p(45, 16), int(5 * s), red, -1)
    cv2.line(img, p(45, 21), p(42, 24), red, thick)
    pts_spine = np.array([p(42, 24), p(40, 30), p(39, 34), p(42, 38)], dtype=np.int32)
    cv2.polylines(img, [pts_spine], False, red, thick)
    cv2.line(img, p(34, 25), p(48, 23), red, thick)
    cv2.line(img, p(34, 25), p(33, 32), red, thin)
    cv2.line(img, p(48, 23), p(50, 30), red, thin)
    cv2.line(img, p(37, 38), p(47, 38), red, thick)
    cv2.line(img, p(37, 38), p(34, 48), red, thin)
    cv2.line(img, p(47, 38), p(50, 48), red, thin)
    cv2.line(img, p(36, 50), p(48, 58), red, thick)
    cv2.line(img, p(48, 50), p(36, 58), red, thick)

    # Divider line
    cv2.line(img, p(32, 10), p(32, 58), white_a, thin)

    return img


def png_to_icns(png_path: Path, icns_path: Path) -> None:
    """Convert PNG to icns using macOS sips + iconutil."""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        iconset = Path(tmpdir) / "icon.iconset"
        iconset.mkdir()

        sizes = [16, 32, 64, 128, 256, 512, 1024]
        for sz in sizes:
            out = iconset / f"icon_{sz}x{sz}.png"
            subprocess.run(
                ["sips", "-z", str(sz), str(sz), str(png_path), "--out", str(out)],
                capture_output=True,
            )
            if sz <= 512:
                out2x = iconset / f"icon_{sz//2}x{sz//2}@2x.png"
                subprocess.run(
                    ["sips", "-z", str(sz), str(sz), str(png_path), "--out", str(out2x)],
                    capture_output=True,
                )

        # 1024x1024 serves as 512x512@2x
        src_1024 = iconset / "icon_1024x1024.png"
        dst_512_2x = iconset / "icon_512x512@2x.png"
        if src_1024.exists():
            src_1024.rename(dst_512_2x)

        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset), "-o", str(icns_path)],
            check=True,
        )


def main() -> None:
    RESOURCES.mkdir(exist_ok=True)

    icon = draw_icon()
    png_path = RESOURCES / "icon.png"
    cv2.imwrite(str(png_path), icon)
    print(f"Generated {png_path}")

    icns_path = RESOURCES / "icon.icns"
    png_to_icns(png_path, icns_path)
    print(f"Generated {icns_path}")


if __name__ == "__main__":
    main()
