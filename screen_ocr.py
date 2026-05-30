#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
航天发射遥测数据OCR可视化工具 —— 截图模式 / 视频截取模式，识别文字与数字，输出到终端，可保存 CSV / Excel。
创作者：卡门线的落日
"""

from __future__ import annotations

import sys
from check_deps import ensure_deps

if not ensure_deps():
    sys.exit(1)

import argparse
import csv
import re
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

import mss
import numpy as np
from PIL import Image, ImageGrab

from realtime_charts import (
    RealtimeChartManager,
    show_chart_config_dialog,
    show_chart_mapping_terminal,
)

OcrContentMode = Literal["digits", "all"]
OcrSpeedMode = Literal["normal", "fast"]
EngineKey = tuple[OcrContentMode, OcrSpeedMode]


def _enable_windows_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_enable_windows_dpi_awareness()

_ocr_engines: dict[EngineKey, object] = {}
_ocr_thread_local = threading.local()
_mss_local = threading.local()
OCR_MAX_SIDE_LEN = 960
OCR_DET_LIMIT_SIDE = 480
SCREEN_SETTLE_SEC = 0.05
SAMPLE_INTERVAL = 0.2
MAX_REGIONS = 5


@dataclass
class OcrLine:
    index: int
    text: str
    confidence: float


@dataclass
class TimedSample:
    timestamp: str
    regions: list[str]


@dataclass
class MultiRegionSnapshot:
    timestamp: str
    regions: list[str]


def _create_ocr_engine(content_mode: OcrContentMode, speed_mode: OcrSpeedMode = "normal"):
    from rapidocr_onnxruntime import RapidOCR

    if speed_mode == "fast":
        engine = RapidOCR(
            use_det=False,
            use_cls=False,
            print_verbose=False,
        )
    else:
        limit = 560 if content_mode == "digits" else OCR_DET_LIMIT_SIDE
        engine = RapidOCR(
            use_cls=False,
            det_limit_side_len=limit,
            print_verbose=False,
        )
    warmup = np.full((48, 160, 3), 255, dtype=np.uint8)
    engine(warmup)
    return engine


def parse_ocr_item(item) -> tuple[str, float]:
    """兼容 RapidOCR 两种返回格式：[box, text, score] 或 [text, score]。"""
    if not item:
        return "", 0.0

    if len(item) >= 3:
        text = str(item[1]).strip()
        try:
            score = float(item[2])
        except (TypeError, ValueError):
            score = 0.0
        return text, score

    if len(item) == 2:
        first, second = item[0], item[1]
        if isinstance(first, (list, tuple, np.ndarray)):
            return str(second).strip(), 0.0
        try:
            return str(first).strip(), float(second)
        except (TypeError, ValueError):
            return str(first).strip(), 0.0

    return str(item[0]).strip(), 0.0


def _engine_key(content_mode: OcrContentMode, speed_mode: OcrSpeedMode) -> EngineKey:
    return content_mode, speed_mode


def ocr_speed_mode_label(speed_mode: OcrSpeedMode) -> str:
    if speed_mode == "fast":
        return "快速模式（跳过检测，适合单行数字/文字）"
    return "普通模式（含检测，更准确）"


def get_ocr_engine(
    content_mode: OcrContentMode = "all", speed_mode: OcrSpeedMode = "normal"
):
    global _ocr_engines
    key = _engine_key(content_mode, speed_mode)
    if key not in _ocr_engines:
        print(
            f"正在加载 OCR 模型（{ocr_content_mode_label(content_mode)}，"
            f"{ocr_speed_mode_label(speed_mode)}）…"
        )
        _ocr_engines[key] = _create_ocr_engine(content_mode, speed_mode)
        print("OCR 模型就绪。")
    return _ocr_engines[key]


def get_thread_ocr_engine(
    content_mode: OcrContentMode, speed_mode: OcrSpeedMode = "normal"
):
    engines: dict[EngineKey, object] | None = getattr(_ocr_thread_local, "engines", None)
    if engines is None:
        engines = {}
        _ocr_thread_local.engines = engines
    key = _engine_key(content_mode, speed_mode)
    if key not in engines:
        engines[key] = _create_ocr_engine(content_mode, speed_mode)
    return engines[key]


def _get_mss() -> mss.mss:
    sct = getattr(_mss_local, "sct", None)
    if sct is None:
        sct = mss.mss()
        _mss_local.sct = sct
    return sct


def read_single_key(options: dict[bytes, str]) -> str | None:
    """等待用户按下单键；options 为 {键字节: 返回值}，Esc 固定为 None。"""
    if sys.platform == "win32":
        import msvcrt

        while True:
            if msvcrt.kbhit():
                ch = msvcrt.getch()
                if ch in (b"\x1b",):
                    return None
                if ch in options:
                    return options[ch]
            time.sleep(0.05)
    else:
        keys = "/".join(v for v in options.values())
        choice = input(f"请输入 {keys}（Esc 取消）: ").strip().lower()
        for ch, val in options.items():
            if choice == ch.decode("ascii", errors="ignore").lower():
                return val
        return None


def show_main_menu() -> str | None:
    """显示主菜单，按 1/2 选择模式。"""
    print()
    print("=" * 50)
    print("  航天发射遥测数据OCR可视化工具")
    print("  创作者：卡门线的落日")
    print("=" * 50)
    print("  [1] 截图模式    - 框选一次，识别并输出")
    print("  [2] 视频截取    - 框选后每 0.2s 采样，回车停止")
    print("  [Esc] 退出")
    print("=" * 50)
    print("请按键盘选择…")
    return read_single_key({b"1": "1", b"2": "2"})


def show_video_speed_menu() -> OcrSpeedMode | None:
    """视频截取专用：普通 / 快速 OCR。"""
    print()
    print("-" * 50)
    print("  视频 OCR 速度")
    print("-" * 50)
    print("  [a] 普通模式  - 含文字检测，适应背景与多行")
    print("  [b] 快速模式  - 跳过检测，框内单行文字/数字时更快")
    print("  [Esc] 取消")
    print("-" * 50)
    print("请按键盘选择…")

    choice = read_single_key(
        {b"a": "normal", b"A": "normal", b"b": "fast", b"B": "fast"}
    )
    return choice  # type: ignore[return-value]


def show_ocr_content_menu() -> OcrContentMode | None:
    """选择 OCR 识别范围：仅数字 / 全部。"""
    print()
    print("-" * 50)
    print("  OCR 识别范围")
    print("-" * 50)
    print("  [a] 仅识别数字")
    print("  [b] 识别全部文字与数字")
    print("  [Esc] 取消")
    print("-" * 50)
    print("请按键盘选择…")

    choice = read_single_key({b"a": "digits", b"A": "digits", b"b": "all", b"B": "all"})
    return choice  # type: ignore[return-value]


def show_region_count_menu() -> int | None:
    """选择同时框选识别的区域数量（1-5）。"""
    print()
    print("-" * 50)
    print("  框选区域数量")
    print("-" * 50)
    print("  [1] 1 个区域")
    print("  [2] 2 个区域")
    print("  [3] 3 个区域")
    print("  [4] 4 个区域")
    print("  [5] 5 个区域")
    print("  [Esc] 取消")
    print("-" * 50)
    print("请按键盘选择 1-5…")

    choice = read_single_key(
        {b"1": "1", b"2": "2", b"3": "3", b"4": "4", b"5": "5"}
    )
    return int(choice) if choice else None


def region_column_headers(region_count: int) -> list[str]:
    return ["时间戳"] + [f"区域{i}" for i in range(1, region_count + 1)]


def format_region_display(text: str) -> str:
    if not text:
        return "(空)"
    return text.replace("\n", " | ")


def ocr_content_mode_label(mode: OcrContentMode) -> str:
    return "仅数字" if mode == "digits" else "全部文字与数字"


def extract_digits_from_text(text: str) -> str:
    numbers = re.findall(r"[-+]?\d+(?:\.\d+)?", text)
    return " ".join(numbers)


def apply_content_mode(lines: list[OcrLine], mode: OcrContentMode) -> list[OcrLine]:
    if mode == "all":
        return lines

    filtered: list[OcrLine] = []
    for line in lines:
        digits_text = extract_digits_from_text(line.text)
        if digits_text:
            filtered.append(OcrLine(0, digits_text, line.confidence))
    return [OcrLine(i, row.text, row.confidence) for i, row in enumerate(filtered, start=1)]


def select_region_with_mouse(hint: str | None = None) -> tuple[int, int, int, int] | None:
    """全屏半透明遮罩，鼠标拖选矩形区域。Esc 取消。"""
    import tkinter as tk

    region: list[int] | None = None
    start: list[int] = [0, 0]
    rect_id: list[int | None] = [None]

    root = tk.Tk()
    root.title("框选识别区域")
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", 0.35)
    root.configure(bg="black")
    root.bind("<Escape>", lambda _e: root.destroy())

    canvas = tk.Canvas(root, cursor="cross", bg="black", highlightthickness=0)
    canvas.pack(fill=tk.BOTH, expand=True)

    default_hint = "按住鼠标左键拖选要识别的区域，松开确认；按 Esc 取消"
    canvas.create_text(
        root.winfo_screenwidth() // 2,
        40,
        text=hint or default_hint,
        fill="white",
        font=("Microsoft YaHei UI", 14),
    )

    def on_press(event: tk.Event) -> None:
        start[0], start[1] = event.x, event.y
        if rect_id[0] is not None:
            canvas.delete(rect_id[0])
        rect_id[0] = canvas.create_rectangle(
            start[0], start[1], event.x, event.y, outline="#00ff88", width=2
        )

    def on_drag(event: tk.Event) -> None:
        if rect_id[0] is not None:
            canvas.coords(rect_id[0], start[0], start[1], event.x, event.y)

    def on_release(event: tk.Event) -> None:
        nonlocal region
        x1, y1 = min(start[0], event.x), min(start[1], event.y)
        x2, y2 = max(start[0], event.x), max(start[1], event.y)
        if x2 - x1 >= 8 and y2 - y1 >= 8:
            region = [x1, y1, x2, y2]
        root.destroy()

    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", on_release)
    root.mainloop()

    if region is None:
        return None
    return region[0], region[1], region[2], region[3]


def select_multiple_regions(
    count: int, *, purpose: str = "识别"
) -> list[tuple[int, int, int, int]] | None:
    """依次框选 count 个区域。"""
    boxes: list[tuple[int, int, int, int]] = []
    for i in range(1, count + 1):
        hint = f"{purpose}：请框选第 {i}/{count} 个区域，松开确认；Esc 取消"
        print(f"请框选区域 {i}/{count}…")
        box = select_region_with_mouse(hint=hint)
        if box is None:
            print("已取消框选。")
            return None
        boxes.append(box)
        print(
            f"  区域 {i}: ({box[0]}, {box[1]}) - ({box[2]}, {box[3]})"
        )
    return boxes


def capture_region_np(
    box: tuple[int, int, int, int], *, settle: bool = True
) -> np.ndarray:
    """截取屏幕区域，直接返回 RGB numpy 数组。"""
    x1, y1, x2, y2 = box
    width, height = x2 - x1, y2 - y1
    if settle:
        time.sleep(SCREEN_SETTLE_SEC)

    try:
        sct = _get_mss()
        shot = sct.grab({"left": x1, "top": y1, "width": width, "height": height})
        img = np.frombuffer(shot.bgra, dtype=np.uint8).reshape(height, width, 4)
        return img[:, :, :3][:, :, ::-1].copy()
    except Exception:
        return np.array(ImageGrab.grab(bbox=(x1, y1, x2, y2)).convert("RGB"))


def capture_region(box: tuple[int, int, int, int], *, settle: bool = True) -> Image.Image:
    """截取屏幕指定矩形（物理像素坐标）。"""
    return Image.fromarray(capture_region_np(box, settle=settle))


def prepare_ocr_image(
    arr: np.ndarray,
    content_mode: OcrContentMode,
    speed_mode: OcrSpeedMode = "normal",
) -> np.ndarray:
    """过大截图缩放到合适尺寸；快速模式不缩放以省时间。"""
    if speed_mode == "fast":
        return arr

    h, w = arr.shape[:2]
    max_side = max(h, w)
    limit = 640 if content_mode == "digits" else OCR_MAX_SIDE_LEN
    if max_side <= limit:
        return arr
    scale = limit / max_side
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    img = Image.fromarray(arr)
    img = img.resize((new_w, new_h), Image.BILINEAR)
    return np.ascontiguousarray(img)


def run_ocr(
    image: Image.Image | np.ndarray,
    engine=None,
    content_mode: OcrContentMode = "all",
    speed_mode: OcrSpeedMode = "normal",
) -> list[OcrLine]:
    engine = engine or get_ocr_engine(content_mode, speed_mode)
    if isinstance(image, Image.Image):
        arr = np.ascontiguousarray(image.convert("RGB"))
    else:
        arr = image
    arr = prepare_ocr_image(arr, content_mode, speed_mode)
    result, _ = engine(arr)

    lines: list[OcrLine] = []
    if not result:
        return lines

    for i, item in enumerate(result, start=1):
        text, score = parse_ocr_item(item)
        if not text:
            continue
        lines.append(OcrLine(index=i, text=text, confidence=score))
    return apply_content_mode(lines, content_mode)


def merge_ocr_text(lines: list[OcrLine]) -> str:
    return "\n".join(r.text for r in lines)


def _ocr_array(
    arr: np.ndarray,
    *,
    content_mode: OcrContentMode,
    speed_mode: OcrSpeedMode = "normal",
    engine=None,
) -> str:
    eng = engine or get_ocr_engine(content_mode, speed_mode)
    return merge_ocr_text(run_ocr(arr, eng, content_mode=content_mode, speed_mode=speed_mode))


def ocr_region_text(
    box: tuple[int, int, int, int],
    *,
    engine=None,
    content_mode: OcrContentMode = "all",
    speed_mode: OcrSpeedMode = "normal",
    settle: bool = False,
) -> str:
    arr = capture_region_np(box, settle=settle)
    return _ocr_array(arr, content_mode=content_mode, speed_mode=speed_mode, engine=engine)


def ocr_multiple_regions(
    boxes: list[tuple[int, int, int, int]],
    *,
    engine=None,
    content_mode: OcrContentMode = "all",
    speed_mode: OcrSpeedMode = "normal",
    settle: bool = False,
) -> list[str]:
    if not boxes:
        return []

    arrays = [
        capture_region_np(box, settle=settle and i == 0)
        for i, box in enumerate(boxes)
    ]

    if len(arrays) == 1:
        return [
            _ocr_array(
                arrays[0],
                content_mode=content_mode,
                speed_mode=speed_mode,
                engine=engine,
            )
        ]

    from concurrent.futures import ThreadPoolExecutor

    def _run(arr: np.ndarray) -> str:
        thread_engine = get_thread_ocr_engine(content_mode, speed_mode)
        return _ocr_array(
            arr,
            content_mode=content_mode,
            speed_mode=speed_mode,
            engine=thread_engine,
        )

    with ThreadPoolExecutor(max_workers=len(arrays)) as executor:
        return list(executor.map(_run, arrays))


def format_timestamp(dt: datetime | None = None) -> str:
    dt = dt or datetime.now()
    return dt.strftime("%Y-%m-%d %H:%M:%S.") + f"{dt.microsecond // 1000:03d}"


def print_multi_region_result(
    timestamp: str, regions: list[str], *, title: str = "OCR 识别结果"
) -> None:
    print("\n" + "=" * 50)
    print(title)
    print("=" * 50)
    print(f"时间戳: {timestamp}")
    if not any(regions):
        print("(所有区域均未识别到内容)")
    else:
        for i, text in enumerate(regions, start=1):
            print(f"[区域{i}] {format_region_display(text)}")
    print("-" * 50)
    row = " | ".join(format_region_display(t) for t in regions)
    print(f"汇总: {timestamp}  |  {row}")
    print("=" * 50 + "\n")


def print_timed_sample_line(sample_no: int, timestamp: str, regions: list[str]) -> None:
    cols = "  |  ".join(
        f"区域{i}: {format_region_display(t)}" for i, t in enumerate(regions, start=1)
    )
    print(f"[{sample_no:04d}] {timestamp}  |  {cols}")


def save_multi_region_csv(
    path: Path, rows: list[tuple[str, list[str]]], region_count: int
) -> None:
    headers = region_column_headers(region_count)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for timestamp, regions in rows:
            writer.writerow([timestamp, *regions])


def save_multi_region_excel(
    path: Path, rows: list[tuple[str, list[str]]], region_count: int
) -> None:
    import pandas as pd

    headers = region_column_headers(region_count)
    data = [[timestamp, *regions] for timestamp, regions in rows]
    df = pd.DataFrame(data, columns=headers)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="识别结果", index=False)


def save_timed_csv(
    path: Path, samples: list[TimedSample], region_count: int
) -> None:
    rows = [(s.timestamp, s.regions) for s in samples]
    save_multi_region_csv(path, rows, region_count)


def save_timed_excel(
    path: Path, samples: list[TimedSample], region_count: int
) -> None:
    rows = [(s.timestamp, s.regions) for s in samples]
    save_multi_region_excel(path, rows, region_count)


def save_timed_both(
    samples: list[TimedSample],
    region_count: int,
    base_path: Path | None = None,
) -> tuple[Path, Path]:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    if base_path is None:
        base = Path(__file__).parent / f"video_ocr_{stamp}"
    else:
        base = base_path.with_suffix("")

    csv_path = base.with_suffix(".csv")
    xlsx_path = base.with_suffix(".xlsx")
    save_timed_csv(csv_path, samples, region_count)
    save_timed_excel(xlsx_path, samples, region_count)
    return csv_path, xlsx_path


def resolve_output(path: str | None, fmt: str) -> Path | None:
    if path:
        p = Path(path)
        if p.suffix.lower() in (".csv", ".xlsx", ".xls"):
            return p
        return p.with_suffix(".csv" if fmt == "csv" else ".xlsx")
    return None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="航天发射遥测数据OCR可视化工具 —— 截图模式 / 视频截取模式。",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=["1", "2", "screenshot", "video"],
        help="直接指定模式：1/截图 或 2/视频（跳过菜单）",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="保存路径；截图模式为单文件；视频模式为不含扩展名的基名（同时生成 csv 与 xlsx）",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["csv", "xlsx"],
        default="csv",
        help="截图模式且未指定扩展名时使用的格式（默认 csv）",
    )
    parser.add_argument(
        "--ocr-content",
        choices=["a", "b", "digits", "all"],
        help="OCR 识别范围：a/仅数字 或 b/全部（跳过子菜单）",
    )
    parser.add_argument(
        "--region-count",
        type=int,
        choices=range(1, MAX_REGIONS + 1),
        metavar="N",
        help="框选区域数量 1-5（跳过子菜单）",
    )
    parser.add_argument(
        "--video-speed",
        choices=["a", "b", "normal", "fast"],
        help="视频模式 OCR 速度：a/普通 或 b/快速（跳过子菜单）",
    )
    parser.add_argument(
        "--no-save-prompt",
        action="store_true",
        help="截图模式：识别后不询问是否保存",
    )
    return parser.parse_args(argv)


def prompt_save_snapshot(snapshot: MultiRegionSnapshot, region_count: int) -> None:
    if not any(snapshot.regions):
        return
    try:
        ans = input("是否保存结果？(y/n，默认 n): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if ans not in ("y", "yes", "是"):
        return

    try:
        fmt = input("格式 csv 或 xlsx (默认 csv): ").strip().lower() or "csv"
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if fmt not in ("csv", "xlsx"):
        fmt = "csv"

    default_name = f"ocr_result_{time.strftime('%Y%m%d_%H%M%S')}.{fmt}"
    try:
        name = input(f"文件名 (默认 {default_name}): ").strip() or default_name
    except (EOFError, KeyboardInterrupt):
        print()
        return

    path = Path(name)
    rows = [(snapshot.timestamp, snapshot.regions)]
    if fmt == "csv":
        save_multi_region_csv(path, rows, region_count)
    else:
        save_multi_region_excel(path, rows, region_count)
    print(f"已保存: {path.resolve()}")


def prompt_save_video_samples(
    samples: list[TimedSample], region_count: int, base_path: Path | None = None
) -> None:
    if not samples:
        print("无数据可保存。")
        return
    try:
        ans = input("是否将当前数据保存至 CSV 和 Excel？(y/n，默认 n): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if ans not in ("y", "yes", "是"):
        print("未保存数据。")
        return

    csv_path, xlsx_path = save_timed_both(samples, region_count, base_path)
    print(f"已保存 CSV:   {csv_path.resolve()}")
    print(f"已保存 Excel: {xlsx_path.resolve()}")


class VideoCaptureController:
    """视频采集运行控制：r 运行 / p 暂停 / s 设置 / Enter 结束。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.state: Literal["idle", "running", "paused", "stopped"] = "idle"
        self.settings_requested = False
        self._settings_cooldown_until = 0.0

    def handle_key(self, ch: bytes) -> None:
        if ch in (b"r", b"R"):
            self.start_or_resume()
        elif ch in (b"p", b"P"):
            self.pause()
        elif ch in (b"s", b"S"):
            self.request_settings()
        elif ch in (b"\r", b"\n"):
            self.stop()

    def start_or_resume(self) -> None:
        with self._lock:
            if self.state in ("idle", "paused"):
                self.state = "running"
                print("[控制] 运行中…")

    def pause(self) -> None:
        with self._lock:
            if self.state == "running":
                self.state = "paused"
                print("[控制] 已暂停。")

    def request_settings(self) -> None:
        with self._lock:
            if self.state == "stopped":
                return
            if time.perf_counter() < self._settings_cooldown_until:
                return
            if self.state == "running":
                self.state = "paused"
            self.settings_requested = True
            print("[控制] 进入设置（已暂停）。")

    def mark_settings_closed(self) -> None:
        with self._lock:
            self._settings_cooldown_until = time.perf_counter() + 0.6
            self.settings_requested = False

    def stop(self) -> None:
        with self._lock:
            if self.state != "stopped":
                self.state = "stopped"
                print("[控制] 结束本次采集。")

    def is_stopped(self) -> bool:
        with self._lock:
            return self.state == "stopped"

    def is_running(self) -> bool:
        with self._lock:
            return self.state == "running"

    def consume_settings_request(self) -> bool:
        with self._lock:
            if self.settings_requested:
                self.settings_requested = False
                return True
            return False

    def current_state(self) -> str:
        with self._lock:
            return self.state


def drain_console_input() -> None:
    """清空键盘缓冲，避免弹窗关闭后误触发按键。"""
    if sys.platform != "win32":
        return
    import msvcrt

    while msvcrt.kbhit():
        msvcrt.getch()


def poll_control_keys(controller: VideoCaptureController) -> None:
    """在主线程轮询控制键，避免与 Tkinter/matplotlib 冲突。"""
    if sys.platform == "win32":
        import msvcrt

        while msvcrt.kbhit():
            controller.handle_key(msvcrt.getch())
        return

    import select

    if not select.select([sys.stdin], [], [], 0)[0]:
        return
    try:
        line = sys.stdin.readline()
    except (EOFError, KeyboardInterrupt):
        controller.stop()
        return
    cmd = line.strip().lower()
    if cmd == "r":
        controller.start_or_resume()
    elif cmd == "p":
        controller.pause()
    elif cmd == "s":
        controller.request_settings()
    elif cmd == "":
        controller.stop()


def wait_with_control_poll(
    seconds: float, controller: VideoCaptureController
) -> None:
    """可响应控制键的等待。"""
    if seconds <= 0:
        poll_control_keys(controller)
        return
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        if controller.is_stopped():
            return
        poll_control_keys(controller)
        time.sleep(min(0.03, end - time.perf_counter()))


def print_video_control_help() -> None:
    print()
    print("-" * 50)
    print("  采集控制（请先点击本终端窗口）")
    print("-" * 50)
    print("  r - 开始 / 继续运行")
    print("  p - 暂停")
    print("  s - 设置（终端中配置图表映射）")
    print("  Enter - 结束本次采集")
    print("-" * 50)
    print("按 r 开始运行…")


def open_chart_mapping_settings(
    chart_manager: RealtimeChartManager | None,
    chart_sources: list[int],
    region_count: int,
    controller: VideoCaptureController | None = None,
) -> list[int]:
    if chart_manager is None:
        print("[设置] 当前未启用图表，无法更改映射。")
        if controller is not None:
            controller.mark_settings_closed()
        return chart_sources

    drain_console_input()
    print("[设置] 请在下方终端按提示操作（无需切换窗口）。")
    new_map = show_chart_mapping_terminal(
        len(chart_sources), region_count, chart_sources
    )
    drain_console_input()
    if controller is not None:
        controller.mark_settings_closed()

    try:
        chart_manager._plt.pause(0.05)
    except Exception:
        pass

    if new_map is None:
        return chart_sources
    chart_manager.update_mapping(new_map, region_count)
    print("[设置] 图表映射已更新，历史数据保留。")
    return new_map


def run_screenshot_mode(
    args: argparse.Namespace,
    content_mode: OcrContentMode,
    region_count: int,
) -> int:
    print("\n>>> 截图模式")
    print(f"OCR 范围: {ocr_content_mode_label(content_mode)}")
    print(f"框选区域: {region_count} 个")
    boxes = select_multiple_regions(region_count, purpose="截图识别")
    if boxes is None:
        print("已取消。")
        return 1

    print("正在识别，请稍候…")
    get_ocr_engine(content_mode)
    regions = ocr_multiple_regions(
        boxes, content_mode=content_mode, settle=True
    )
    ts = format_timestamp()
    snapshot = MultiRegionSnapshot(timestamp=ts, regions=regions)
    print_multi_region_result(ts, regions)

    out = resolve_output(args.output, args.format)
    if out is not None:
        rows = [(snapshot.timestamp, snapshot.regions)]
        if out.suffix.lower() == ".csv":
            save_multi_region_csv(out, rows, region_count)
        else:
            save_multi_region_excel(out, rows, region_count)
        print(f"已保存: {out.resolve()}")
    elif not args.no_save_prompt:
        prompt_save_snapshot(snapshot, region_count)

    return 0


def run_video_capture_mode(
    args: argparse.Namespace,
    content_mode: OcrContentMode,
    region_count: int,
    speed_mode: OcrSpeedMode,
) -> int:
    print("\n>>> 视频截取")
    print(f"OCR 范围: {ocr_content_mode_label(content_mode)}")
    print(f"OCR 速度: {ocr_speed_mode_label(speed_mode)}")
    print(f"框选区域: {region_count} 个")
    if speed_mode == "fast":
        print("提示：快速模式请尽量框选单行数字/文字，并减少背景干扰。")
    boxes = select_multiple_regions(region_count, purpose="视频截取")
    if boxes is None:
        print("已取消。")
        return 1

    chart_sources = list(range(region_count))

    chart_manager: RealtimeChartManager | None = None
    if content_mode == "digits":
        print("\n配置实时图表（仅数字模式）…")
        chart_setup = show_chart_config_dialog(region_count)
        if chart_setup is None:
            print("已取消。")
            return 1
        if chart_setup.enabled:
            chart_manager = RealtimeChartManager(chart_setup.channels)
            chart_manager.update_mapping(chart_sources, region_count)
            print("实时图表已打开，采集时将同步更新。")
        else:
            print("已跳过实时图表，仅采集数据。")

    print(f"采样周期: {SAMPLE_INTERVAL}s")
    print(" | ".join(region_column_headers(region_count)))
    drain_console_input()
    print_video_control_help()

    controller = VideoCaptureController()

    engine = get_ocr_engine(content_mode, speed_mode)
    samples: list[TimedSample] = []
    sample_no = 0

    try:
        while not controller.is_stopped():
            poll_control_keys(controller)

            if controller.consume_settings_request():
                chart_sources = open_chart_mapping_settings(
                    chart_manager, chart_sources, region_count, controller
                )
                print("[设置] 已返回。请点击终端后按 r 继续，Enter 结束。")
                continue

            if not controller.is_running():
                time.sleep(0.03)
                continue

            loop_start = time.perf_counter()
            ts = format_timestamp()
            regions = ocr_multiple_regions(
                boxes,
                engine=engine,
                content_mode=content_mode,
                speed_mode=speed_mode,
                settle=False,
            )
            samples.append(TimedSample(timestamp=ts, regions=regions))
            sample_no += 1
            print_timed_sample_line(sample_no, ts, regions)
            if chart_manager is not None:
                chart_manager.add_sample_mapped(ts, regions, chart_sources)

            elapsed = time.perf_counter() - loop_start
            remain = SAMPLE_INTERVAL - elapsed
            wait_with_control_poll(remain, controller)
    finally:
        if chart_manager is not None:
            chart_manager.close()

    print("-" * 50)
    print(f"采集结束，共 {len(samples)} 条记录。")

    base = Path(args.output) if args.output else None
    prompt_save_video_samples(samples, region_count, base)
    return 0


def normalize_video_speed(value: str | None) -> OcrSpeedMode | None:
    if value is None:
        return None
    if value in ("a", "normal"):
        return "normal"
    if value in ("b", "fast"):
        return "fast"
    return None


def normalize_ocr_content(value: str | None) -> OcrContentMode | None:
    if value is None:
        return None
    if value in ("a", "digits"):
        return "digits"
    if value in ("b", "all"):
        return "all"
    return None


def normalize_mode(mode: str | None) -> str | None:
    if mode is None:
        return None
    if mode in ("1", "screenshot"):
        return "1"
    if mode in ("2", "video"):
        return "2"
    return None


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    use_cli_once = bool(args.mode or args.ocr_content or args.region_count or args.video_speed)

    while True:
        if use_cli_once and args.mode:
            mode = normalize_mode(args.mode)
        else:
            mode = show_main_menu()
        if mode is None:
            print("已退出。")
            return 0

        speed_mode: OcrSpeedMode = "normal"
        if mode == "2":
            if use_cli_once and args.video_speed:
                picked = normalize_video_speed(args.video_speed)
            else:
                picked = show_video_speed_menu()
            if picked is None:
                print("已取消。")
                continue
            speed_mode = picked

        if use_cli_once and args.ocr_content:
            content_mode = normalize_ocr_content(args.ocr_content)
        else:
            content_mode = show_ocr_content_menu()
        if content_mode is None:
            print("已取消。")
            continue

        if use_cli_once and args.region_count:
            region_count = args.region_count
        else:
            region_count = show_region_count_menu()
        if region_count is None:
            print("已取消。")
            continue

        get_ocr_engine(content_mode, speed_mode)

        if mode == "1":
            run_screenshot_mode(args, content_mode, region_count)
        else:
            run_video_capture_mode(args, content_mode, region_count, speed_mode)

        use_cli_once = False
        print("\n已返回主菜单。\n")


if __name__ == "__main__":
    sys.exit(main())
