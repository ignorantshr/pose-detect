# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for 坐如弓 macOS app."""

import importlib
import sys
from pathlib import Path

project_root = Path(SPECPATH)
APP_NAME = "坐如弓"

# Locate mediapipe's native C library
mp_tasks_c = Path(importlib.import_module("mediapipe.tasks.c").__path__[0])

a = Analysis(
    [str(project_root / "src" / "pose_detect" / "main.py")],
    pathex=[str(project_root / "src")],
    datas=[
        (str(project_root / "pose_landmarker_lite.task"), "."),
        (str(project_root / "config.toml"), "."),
        (str(project_root / "resources" / "icon.png"), "resources"),
        (str(mp_tasks_c), "mediapipe/tasks/c"),
    ],
    hiddenimports=[
        "pose_detect",
        "pose_detect.config",
        "pose_detect.capture",
        "pose_detect.detector",
        "pose_detect.posture",
        "pose_detect.alert",
        "pose_detect.display",
        "pose_detect.main",
        "mediapipe",
        "mediapipe.tasks.c",
    ],
    noarchive=False,
)

# Strip matplotlib sample data and test images (saves ~30MB, speeds up launch)
a.datas = [d for d in a.datas if not d[0].startswith("mpl-data/sample_data")]
a.datas = [d for d in a.datas if not d[0].startswith("mpl-data/images")]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,
    target_arch="arm64",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)

app = BUNDLE(
    coll,
    name=f"{APP_NAME}.app",
    icon=str(project_root / "resources" / "icon.icns"),
    bundle_identifier="com.haoran.zuorugong",
    info_plist={
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleVersion": "0.1.0",
        "CFBundleShortVersionString": "0.1.0",
        "NSCameraUsageDescription": f"{APP_NAME}需要使用摄像头来检测您的坐姿。",
        "NSHumanReadableCopyright": "Copyright 2026 ignorantshr",
        "LSMinimumSystemVersion": "13.0",
    },
)
