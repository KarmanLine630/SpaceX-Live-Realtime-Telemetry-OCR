# 航天发射遥测数据OCR可视化工具 / Aerospace Launch Telemetry Data OCR Visualization Tool

---

> **创作者 / Creator**：卡门线的落日 / Karman Line's sunset

---
## 直接下载 Windows 可执行文件（无需 Python）

**下载、双击、即用** – 已内嵌 OCR 模型，无需安装任何依赖。

**[下载 Aerospace_Telemetry_OCR_Tool.exe (v2.1.0, 112 MB)](https://github.com/KarmanLine630/SpaceX-Live-Realtime-Telemetry-OCR/releases/latest)**

*首次启动需等待 1‑2 秒初始化 OCR 模型。
## Direct Download for Windows (No Python required)

**Just download, double-click, and run** – the executable bundles everything including the OCR model.

 **[Download Aerospace_Telemetry_OCR_Tool.exe (v2.1.0, 112 MB)](https://github.com/KarmanLine630/SpaceX-Live-Realtime-Telemetry-OCR/releases/latest)**

*First launch may take 1‑2 seconds to initialize the OCR model.


## 目录 / Table of Contents

**中文部分**
- [1. 项目简介](#1-项目简介)
- [2. 功能特性](#2-功能特性)
- [3. 系统要求](#3-系统要求)
- [4. 安装说明](#4-安装说明)
- [5. 使用指南](#5-使用指南)
- [6. 工作原理](#6-工作原理)
- [7. 文件结构](#7-文件结构)
- [8. 版本历史](#8-版本历史)

**English Part**
- [1. Overview](#1-overview)
- [2. Features](#2-features)
- [3. Requirements](#3-requirements)
- [4. Installation](#4-installation)
- [5. Usage](#5-usage)
- [6. How It Works](#6-how-it-works)
- [7. File Structure](#7-file-structure)
- [8. Changelog](#8-changelog)

---

# 中文部分

## 1. 项目简介

航天发射遥测数据OCR可视化工具是一款基于 Python 的桌面应用程序，能够实时捕获屏幕指定区域，利用 OCR（光学字符识别）技术将图像中的文字和数字转换为可编辑文本，并支持导出为 CSV / Excel 文件。

提供**终端版**（`screen_ocr.py`）和**图形界面版**（`screen_ocr_gui.py`）两种运行方式。

### 核心应用场景

- **数据采集**：从无法直接导出的软件界面上定时抓取数字（如传感器读数、股票行情、游戏数据）
- **文字提取**：截取屏幕上无法复制的文字区域
- **实时监控**：配合实时曲线图表，监控数据变化趋势
- **批量记录**：自动将连续采样结果保存为结构化表格

---

## 2. 功能特性

| 功能 | 终端版 | GUI 版 | 说明 |
|------|:------:|:------:|------|
| 截图模式 | ✓ | ✓ | 框选一次，识别并输出结果 |
| 视频截取模式 | ✓ | ✓ | 框选后每 0.2s 连续采样 |
| 多区域框选 (1-5) | ✓ | ✓ | 同时识别多个不同位置 |
| 仅识别数字 | ✓ | ✓ | 过滤掉非数字字符 |
| 识别全部文字 | ✓ | ✓ | 保留所有文字与数字 |
| OCR 普通模式 | ✓ | ✓ | 含文字检测，适应多行与复杂背景 |
| OCR 快速模式 | ✓ | ✓ | 跳过检测步骤，适合单行纯文字 |
| 实时数据图表 | ✓ | ✓ | 仅在「仅数字」模式下可用 |
| 图表通道映射 | ✓ | ✓ | 自定义图表通道与识别框的对应关系 |
| 运行 / 暂停 / 停止 | ✓ | ✓ | 控制视频采集状态 |
| 保存 CSV | ✓ | ✓ | UTF-8 编码 |
| 保存 Excel | ✓ | ✓ | .xlsx 格式 |
| 图形界面 | ✗ | ✓ | 按钮操作，无需键盘 |

---

## 3. 系统要求

- **操作系统**：Windows 10 / 11（推荐），Linux / macOS 部分兼容
- **Python**：3.9 及以上
- **内存**：建议 4 GB 以上（首次加载 OCR 模型约需 500 MB）

---

## 4. 安装说明

### 4.1 安装 Python

如果系统尚未安装 Python，请从 [python.org](https://www.python.org/downloads/) 下载安装。
安装时务必勾选 **"Add python.exe to PATH"**。

也可以双击 `install_python.bat` 自动安装。

### 4.2 安装依赖

```bash
pip install -r requirements.txt
```

或双击 `install.bat`。

### 4.3 依赖列表

| 包名 | 用途 |
|------|------|
| `mss` | 高性能屏幕截图 |
| `Pillow` | 图像处理 |
| `numpy` | 数组运算 |
| `rapidocr-onnxruntime` | OCR 文字识别引擎 |
| `pandas` | Excel 文件读写 |
| `openpyxl` | Excel 格式支持 |
| `matplotlib` | 实时曲线图表 |

---

## 5. 使用指南

### 5.1 终端版（`screen_ocr.py`）

```bash
python screen_ocr.py
```

**操作流程**：

```
1. 主菜单 → 按 [1] 截图模式 或 [2] 视频截取模式
2. 视频模式 → 选择 OCR 速度：[a] 普通 / [b] 快速
3. 选择 OCR 范围：[a] 仅数字 / [b] 全部文字
4. 选择框选区域数量：[1] ~ [5]
5. 鼠标拖选识别区域（全屏半透明遮罩）
6. 截图模式：自动 OCR 并输出结果
   视频模式：按 r 运行 / p 暂停 / s 设置 / Enter 结束
7. 选择是否保存为 CSV / Excel
```

**命令行参数**（跳过交互菜单）：

```bash
python screen_ocr.py -m 1                          # 直接截图模式
python screen_ocr.py -m 2 --ocr-content a --region-count 3  # 视频模式，仅数字，3 区域
python screen_ocr.py -m 1 -o result.csv            # 截图并自动保存
python screen_ocr.py -m 2 --video-speed fast       # 视频快速模式
```

### 5.2 图形界面版（`screen_ocr_gui.py`）

**启动方式**：

```bash
python screen_ocr_gui.py
```

或双击 `run_gui.bat`。

**界面布局**：

```
┌────────────────────────────────────────┐
│      📷 Aerospace Launch Telemetry OCR Tool               │
├────────────────────────────────────────┤
│  ① Mode                               │
│  [📷 Screenshot]  [🎬 Video Capture]  │
├────────────────────────────────────────┤
│  ② Settings                           │
│  Content: ○ Digits  ○ All             │
│  Regions: [1] [2] [3] [4] [5]         │
│  Speed: ○ Normal  ○ Fast (视频时)     │
├────────────────────────────────────────┤
│  [▶ Start & Select Region]  [Exit]    │
├────────────────────────────────────────┤
│  ③ Video Controls                     │
│  [▶ Run] [⏸ Pause] [⚙ Settings]      │
│  [⏹ Stop] [💾 Save Data]              │
│  Status / Samples                     │
├────────────────────────────────────────┤
│  Live Result                          │
│  [0042] 12:00:00.123 | R1: 3.14 | ... │
├────────────────────────────────────────┤
│  Output / Results                     │
│  完整识别日志...                        │
└────────────────────────────────────────┘
```

**操作流程**：

1. 点击 **Screenshot Mode** 或 **Video Capture Mode** 选择模式
2. 在 Settings 中配置识别范围、区域数量、OCR 速度
3. 点击 **▶ Start & Select Region**，用鼠标拖选识别区域
4. 截图模式：自动识别并提示保存
5. 视频模式：
   - 点击 **▶ Run** 开始采样（首次会自动完成初始化）
   - 点击 **⏸ Pause** 暂停 / 恢复
   - 点击 **⚙ Settings** 调整图表通道映射
   - 点击 **⏹ Stop** 结束采集
   - 点击 **💾 Save Data** 保存 CSV + Excel

**实时图表**：在「仅数字」模式下，运行前会询问是否启用。启用后可实时查看各区域数字变化曲线。
通过 **⚙ Settings** 可随时调整图表通道与识别框的映射关系，无需停止采集。

---

## 6. 工作原理

### 6.1 整体架构

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│  屏幕截取     │ →  │  图像预处理   │ →  │  OCR 识别    │
│  (mss/PIL)   │    │  (numpy/PIL) │    │ (RapidOCR)   │
└──────────────┘    └──────────────┘    └──────────────┘
                                               ↓
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│  文件导出     │ ←  │  结果格式化   │ ←  │  内容过滤     │
│ (CSV/Excel)  │    │              │    │ (regex/全部) │
└──────────────┘    └──────────────┘    └──────────────┘
```

### 6.2 OCR 引擎

使用 **RapidOCR**（基于 ONNX Runtime），这是一个轻量级中文 OCR 引擎：

- **普通模式**：先进行文字检测（定位文字区域），再进行识别。适合多行文字、复杂背景。
- **快速模式**：跳过检测步骤，直接对整个截图区域进行识别。适合单行数字或文字，速度更快。
- 过大图像会自动缩放到合适尺寸以平衡速度与精度。

### 6.3 视频采集线程模型

```
主线程 (GUI)                    后台线程 (采样)
──────────                     ────────────
用户点击 Run
  → 启动后台线程 ──────────→   while not stop_event:
  → 处理按钮事件                   采集屏幕 → OCR
       ↕ pause_event              after(0) → 更新 UI
       ↕ stop_event               after(0) → 更新图表
       ↓                          sleep(采样间隔)
用户点击 Stop
  → stop_event.set() ───────→   退出循环
  ← after(0) _on_samp_done ←   清理资源
```

- 暂停用 `threading.Event.wait()` 实现，释放 GIL、零 CPU 占用
- 图表更新通过 `root.after(0, ...)` 调度到主线程，避免跨线程 GUI 操作

### 6.4 区域选择

使用 tkinter 全屏半透明 Toplevel 窗口作为遮罩层，用户鼠标拖选矩形区域。

---

## 7. 文件结构

```
.
├── screen_ocr.py           # 终端版主程序
├── screen_ocr_gui.py       # 图形界面版主程序
├── realtime_charts.py      # 实时图表模块
├── requirements.txt        # Python 依赖
├── run.bat                 # 终端版启动脚本
├── run_gui.bat             # GUI 版启动脚本
├── install.bat             # 依赖安装脚本
├── install_python.bat      # Python 安装引导
├── find_python.bat         # Python 路径查找
└── README.md               # 本文档
```

---

## 8. 版本历史

### v2.1.0 (2026-05-30)

- **新增**：图形界面版（`screen_ocr_gui.py`），按钮点击替代键盘操作
- **新增**：Live Result 实时结果显示面板
- **新增**：GUI 版图表映射设置对话框（下拉框选择，无需终端输入）
- **修复**：有图表时暂停卡死的问题（`plt.pause` 重入事件循环）
- **修复**：Settings 修改图表通道后不生效的问题（快照 vs 实时读取）
- **修复**：暂停按钮导致线程退出无法恢复的问题（改用 `threading.Event`）
- **改进**：`add_sample_mapped` 新增 `flush_gui` 参数，支持嵌入 GUI 场景
- **改进**：`show_chart_config_dialog` 新增 `parent` 参数，支持嵌入 GUI

### v2.0.0 (初始版本)

- 截图模式：框选一次，识别输出
- 视频截取模式：框选后每 0.2s 连续采样
- 多区域框选：支持 1-5 个同时识别区域
- 识别范围：仅数字 / 全部文字
- OCR 速度：普通模式 / 快速模式
- 实时数据图表（仅数字模式）
- 图表通道映射（终端交互）
- CSV / Excel 导出
- 运行中暂停 / 恢复 / 停止控制

---

# English Part

## 1. Overview

Aerospace Launch Telemetry Data OCR Visualization Tool is a Python-based desktop application that captures designated screen regions in real time, uses OCR (Optical Character Recognition) to convert text and digits into editable data, and supports exporting to CSV / Excel files.

Two versions are provided: **Terminal** (`screen_ocr.py`) and **GUI** (`screen_ocr_gui.py`).

### Core Use Cases

- **Data collection**: Periodically capture numeric readings from software that lacks export functionality (sensor data, stock tickers, game stats)
- **Text extraction**: Grab text from screen areas where copy-paste is unavailable
- **Real-time monitoring**: Visualize data trends with real-time curve charts
- **Batch recording**: Automatically save continuous sampling results as structured tables

---

## 2. Features

| Feature | Terminal | GUI | Description |
|---------|:--------:|:---:|-------------|
| Screenshot mode | ✓ | ✓ | Capture once, OCR, output |
| Video capture mode | ✓ | ✓ | Continuous sampling every 0.2s |
| Multi-region (1-5) | ✓ | ✓ | Recognize multiple areas simultaneously |
| Digits only | ✓ | ✓ | Filter out non-numeric characters |
| All text | ✓ | ✓ | Keep all text and digits |
| Normal OCR | ✓ | ✓ | With text detection, handles multi-line |
| Fast OCR | ✓ | ✓ | Skip detection, ideal for single-line text |
| Real-time chart | ✓ | ✓ | Digits-only mode only |
| Chart channel mapping | ✓ | ✓ | Customize chart ↔ region assignment |
| Run / Pause / Stop | ✓ | ✓ | Control video sampling state |
| Save CSV | ✓ | ✓ | UTF-8 encoded |
| Save Excel | ✓ | ✓ | .xlsx format |
| Graphical UI | ✗ | ✓ | Button-based, no keyboard needed |

---

## 3. Requirements

- **OS**: Windows 10 / 11 (recommended), Linux / macOS partially supported
- **Python**: 3.9+
- **RAM**: 4 GB+ recommended (~500 MB for initial OCR model load)

---

## 4. Installation

### 4.1 Install Python

Download from [python.org](https://www.python.org/downloads/). Ensure **"Add python.exe to PATH"** is checked during installation.

Alternatively, double-click `install_python.bat`.

### 4.2 Install Dependencies

```bash
pip install -r requirements.txt
```

Or double-click `install.bat`.

### 4.3 Dependency List

| Package | Purpose |
|---------|---------|
| `mss` | High-performance screen capture |
| `Pillow` | Image processing |
| `numpy` | Array operations |
| `rapidocr-onnxruntime` | OCR recognition engine |
| `pandas` | Excel read/write |
| `openpyxl` | Excel format support |
| `matplotlib` | Real-time curve charts |

---

## 5. Usage

### 5.1 Terminal Version (`screen_ocr.py`)

```bash
python screen_ocr.py
```

**Workflow**:

```
1. Main menu → press [1] Screenshot or [2] Video capture
2. Video mode → choose OCR speed: [a] Normal / [b] Fast
3. Choose OCR content: [a] Digits only / [b] All text
4. Choose region count: [1] ~ [5]
5. Drag mouse to select region (fullscreen semi-transparent overlay)
6. Screenshot: auto OCR and output
   Video: press r to run / p to pause / s for settings / Enter to stop
7. Optionally save to CSV / Excel
```

**Command-line arguments** (skip interactive menus):

```bash
python screen_ocr.py -m 1                              # Screenshot mode
python screen_ocr.py -m 2 --ocr-content a --region-count 3  # Video, digits only, 3 regions
python screen_ocr.py -m 1 -o result.csv                # Screenshot with auto-save
python screen_ocr.py -m 2 --video-speed fast           # Video fast mode
```

### 5.2 GUI Version (`screen_ocr_gui.py`)

**Launch**:

```bash
python screen_ocr_gui.py
```

Or double-click `run_gui.bat`.

**Layout**:

```
┌────────────────────────────────────────┐
│      Aerospace Launch Telemetry OCR Tool                  │
├────────────────────────────────────────┤
│  1. Mode                              │
│  [Screenshot]  [Video Capture]        │
├────────────────────────────────────────┤
│  2. Settings                          │
│  Content: Digits only / All           │
│  Regions: [1] [2] [3] [4] [5]        │
│  Speed: Normal / Fast (video mode)    │
├────────────────────────────────────────┤
│  [Start & Select Region]  [Exit]      │
├────────────────────────────────────────┤
│  3. Video Controls                    │
│  [Run] [Pause] [Settings]             │
│  [Stop] [Save Data]                   │
│  Status / Samples                     │
├────────────────────────────────────────┤
│  Live Result                          │
│  [0042] 12:00:00.123 | R1: 3.14 | ... │
├────────────────────────────────────────┤
│  Output / Results                     │
│  Full recognition log...              │
└────────────────────────────────────────┘
```

**Workflow**:

1. Click **Screenshot Mode** or **Video Capture Mode**
2. Configure content mode, region count, and OCR speed in Settings
3. Click **Start & Select Region**, drag mouse to select screen regions
4. Screenshot: auto-recognize, then prompt to save
5. Video mode:
   - Click **Run** to start sampling (auto-initializes on first run)
   - Click **Pause** to pause / resume
   - Click **Settings** to adjust chart channel mapping
   - Click **Stop** to end sampling
   - Click **Save Data** to export CSV + Excel

**Real-time Chart**: In digits-only mode, you will be prompted to enable charts before sampling starts. Chart channel mapping can be adjusted anytime via the **Settings** button without stopping the capture.

---

## 6. How It Works

### 6.1 Architecture

```
┌──────────┐    ┌──────────┐    ┌──────────┐
│ Capture  │ →  │ Preprocess│ →  │ OCR      │
│ (mss/PIL)│    │(numpy/PIL)│    │(RapidOCR)│
└──────────┘    └──────────┘    └──────────┘
                                      ↓
┌──────────┐    ┌──────────┐    ┌──────────┐
│ Export   │ ←  │ Format   │ ←  │ Filter   │
│(CSV/XLSX)│    │          │    │(regex)   │
└──────────┘    └──────────┘    └──────────┘
```

### 6.2 OCR Engine

Uses **RapidOCR** (ONNX Runtime based), a lightweight Chinese-English OCR engine:

- **Normal mode**: Text detection first (locate text regions), then recognition. Suitable for multi-line text and complex backgrounds.
- **Fast mode**: Skip detection, directly recognize the entire image. Faster for single-line digits/text.
- Large images are automatically scaled to balance speed and accuracy.

### 6.3 Video Sampling Thread Model

```
Main thread (GUI)               Background thread
────────────────                 ─────────────────
User clicks Run
  → start bg thread ────────→   while not stop_event:
  → handle button events            capture → OCR
       pause_event                    after(0) → update UI
       stop_event                     after(0) → update chart
       ↓                              sleep(interval)
User clicks Stop
  → stop_event.set() ────────→    exit loop
  ← after(0) _on_samp_done ←    cleanup
```

- Pause uses `threading.Event.wait()`, releasing the GIL with zero CPU
- Chart updates are scheduled via `root.after(0, ...)` to the main thread, avoiding cross-thread GUI operations

### 6.4 Region Selection

A fullscreen semi-transparent Toplevel window serves as an overlay. Users drag the mouse to select rectangular regions.

---

## 7. File Structure

```
.
├── screen_ocr.py           # Terminal version
├── screen_ocr_gui.py       # GUI version
├── realtime_charts.py      # Real-time chart module
├── requirements.txt        # Python dependencies
├── run.bat                 # Terminal launcher
├── run_gui.bat             # GUI launcher
├── install.bat             # Dependency installer
├── install_python.bat      # Python install helper
├── find_python.bat         # Python path finder
└── README.md               # This document
```

---

## 8. Changelog

### v2.1.0 (2026-05-30)

- **New**: GUI version (`screen_ocr_gui.py`) with button-based interaction
- **New**: Live Result display panel for real-time sample preview
- **New**: GUI chart mapping dialog (dropdown selection, no terminal input needed)
- **Fix**: Pause freeze when real-time chart is active (`plt.pause` re-entrant event loop)
- **Fix**: Settings chart mapping changes not applying (snapshot vs live read)
- **Fix**: Pause causing thread exit and inability to resume (migrated to `threading.Event`)
- **Improve**: `add_sample_mapped` added `flush_gui` parameter for embedded GUI scenarios
- **Improve**: `show_chart_config_dialog` added `parent` parameter for GUI embedding

### v2.0.0 (Initial Release)

- Screenshot mode: capture once, recognize, output
- Video capture mode: continuous sampling every 0.2s after region selection
- Multi-region selection: 1-5 simultaneous regions
- Content modes: digits only / all text
- OCR speed: normal / fast
- Real-time data charts (digits-only mode)
- Chart channel mapping (terminal interaction)
- CSV / Excel export
- Run / Pause / Stop controls during capture
