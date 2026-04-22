# 坐如弓

Real-time posture detection for macOS — monitors your sitting posture via webcam and alerts when you slouch.

[中文](#中文说明) | [English](#english)

---

## 中文说明

坐如弓是一款 macOS 坐姿检测工具。通过摄像头实时监测坐姿，当检测到头部前探、含胸驼背或肩膀倾斜时，发出声音和系统通知提醒。

### 功能

- **三项坐姿指标**：头部前探、含胸驼背、肩膀倾斜
- **个人校准**：启动时采集你的标准坐姿作为基线，检测偏离程度而非固定阈值
- **macOS 原生通知**：不良坐姿持续数秒后弹出系统通知 + 声音提醒
- **多人检测**：检测到多人时自动暂停提醒（避免路过的人触发误报）
- **标准坐姿参考线**：画面上显示垂直参考线与实际骨骼对比
- **多显示器支持**：窗口自动打开在鼠标所在的屏幕
- **校准持久化**：校准数据保存到本地，重启无需重新校准
- **可配置**：所有阈值、检测频率、窗口大小均可通过 config.toml 调整

### 安装

#### 从 DMG 安装

下载 `坐如弓.dmg`，打开后将应用拖入 Applications 文件夹。

#### 从源码运行

需要 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)：

```bash
git clone <repo-url> && cd pose-detect
```

下载 MediaPipe 模型文件到项目根目录：

```bash
curl -sL -o pose_landmarker_lite.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task
```

安装依赖并运行：

```bash
uv sync
uv run pose-detect
```

### 使用

1. 启动应用，对准摄像头
2. 首次运行会进入校准模式 — **请坐直**，等待进度条完成（约 2 秒）
3. 校准完成后进入检测模式，状态栏显示当前坐姿状态
4. 不良坐姿持续 3 秒后触发提醒（可配置）

**快捷键：**
- `q` — 退出
- `r` — 重新校准

### 配置

配置文件位于 `~/Library/Application Support/坐如弓/config.toml`，首次启动时自动生成。

```toml
[camera]
index = 0                      # 摄像头编号（0 = 默认）
window_width = 640             # 显示窗口宽度
window_height = 480            # 显示窗口高度
detect_interval_ms = 500       # 检测间隔（毫秒），越小越耗 CPU

[thresholds]
head_forward_drop = 0.10       # 鼻子比值下降 10% 判定为头部前探
hunch_drop = 0.10              # 颈部比值下降 10% 判定为含胸驼背
shoulder_tilt_delta = 0.15     # 肩膀倾斜偏差阈值
calibration_frames = 60        # 校准采样帧数

[alert]
sustain_seconds = 3.0          # 不良坐姿持续多久后提醒
cooldown_seconds = 30.0        # 两次提醒的最小间隔
sound_enabled = true           # 声音提醒
sound_name = "Funk"            # macOS 系统声音名称
notification_enabled = true    # 系统通知
```

### 打包

```bash
# 打包为 DMG
bash scripts/build_dmg.sh

# 仅打包 .app
uv run pyinstaller posture_detection.spec --noconfirm
xattr -cr "dist/坐如弓.app"
```

---

## English

坐如弓 (zuò rú gōng, "sit like a bow") is a macOS posture detection tool. It monitors your sitting posture via webcam using MediaPipe Pose and alerts you when it detects bad posture.

### Features

- **Three posture metrics**: head forward tilt, hunching/slouching, shoulder tilt
- **Personal calibration**: captures your good posture as a baseline on startup; detects deviations rather than using fixed thresholds
- **Native macOS notifications**: sound + system notification after sustained bad posture
- **Multi-person detection**: automatically pauses alerts when >1 person is visible
- **Posture reference line**: displays a vertical reference line alongside your actual skeleton
- **Multi-monitor support**: window opens centered on the active screen
- **Persistent calibration**: saves calibration data locally; no recalibration needed on restart
- **Configurable**: all thresholds, detection frequency, and window size adjustable via config.toml

### Install

#### From DMG

Download `坐如弓.dmg`, open it, and drag the app to your Applications folder.

#### From Source

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/):

```bash
git clone <repo-url> && cd pose-detect
```

Download the MediaPipe model file to the project root:

```bash
curl -sL -o pose_landmarker_lite.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task
```

Install dependencies and run:

```bash
uv sync
uv run pose-detect
```

### Usage

1. Launch the app and face the camera
2. On first run, the app enters calibration mode — **sit up straight** and wait for the progress bar (~2 seconds)
3. After calibration, the app enters detection mode showing your posture status
4. Bad posture sustained for 3 seconds triggers an alert (configurable)

**Keys:**
- `q` — quit
- `r` — recalibrate

### Configuration

Config file is at `~/Library/Application Support/坐如弓/config.toml`, auto-generated on first launch. See the [中文配置说明](#配置) above for all options.

### Building

```bash
# Build DMG
bash scripts/build_dmg.sh

# Build .app only
uv run pyinstaller posture_detection.spec --noconfirm
xattr -cr "dist/坐如弓.app"
```

### Tech Stack

- **Pose detection**: MediaPipe PoseLandmarker (lite model)
- **Camera & display**: OpenCV + PIL (for CJK text rendering)
- **macOS integration**: PyObjC (Dock icon, notifications, quit handling)
- **Packaging**: PyInstaller → .app → DMG
- **Language**: Python 3.11, managed by uv

## License

[Apache License 2.0](LICENSE)
